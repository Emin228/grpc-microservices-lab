from concurrent import futures
import asyncio

import grpc
import pytest
from grpc_reflection.v1alpha import reflection_pb2, reflection_pb2_grpc

import greeter_server
import helloworld_pb2 as hello
import helloworld_pb2_grpc as hello_grpc
import stats_server
import stats_pb2 as stats
import stats_pb2_grpc as stats_grpc
import library_server
from library.v1 import library_pb2 as lib, library_service_pb2 as rpc, library_service_pb2_grpc as lib_grpc


@pytest.fixture
def endpoint():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    hello_grpc.add_GreeterServicer_to_server(greeter_server.Greeter(), server)
    stats_grpc.add_StatsServicer_to_server(stats_server.StatsServicer(), server)
    lib_grpc.add_LibraryServiceServicer_to_server(library_server.LibraryService(), server)
    from grpc_reflection.v1alpha import reflection
    reflection.enable_server_reflection(['library.v1.LibraryService', reflection.SERVICE_NAME], server)
    port = server.add_insecure_port('127.0.0.1:0')
    server.start()
    try:
        yield f'127.0.0.1:{port}'
    finally:
        server.stop(0).wait()


def test_hello(endpoint):
    with grpc.insecure_channel(endpoint) as ch:
        stub=hello_grpc.GreeterStub(ch)
        assert stub.SayHello(hello.HelloRequest(name='Emin'), timeout=2).message == 'Hello, Emin!'
        assert stub.SayHelloAgain(hello.HelloRequest(name='Emin'), timeout=2).message == 'Hello again, Emin!'
        assert 'Emin' in stub.SayMyName(hello.MyNameRequest(name='Emin'), timeout=2).message
        assert 'Emin' in stub.SayMyName(hello.MyNameReply(message='Emin'), timeout=2).message


def test_streaming(endpoint):
    with grpc.insecure_channel(endpoint) as ch:
        stub=stats_grpc.StatsStub(ch)
        assert [x.value for x in stub.Countdown(stats.CountdownRequest(start=3), timeout=3)] == [3,2,1,0]
        answer=stub.Sum(iter(stats.Number(value=v) for v in [1,2,3.5,10]), timeout=2)
        assert (answer.total,answer.count)==(16.5,4)
        assert [x.average for x in stub.RunningAverage(iter(stats.Number(value=v) for v in [10,20,30,40]),timeout=2)]==[10,15,20,25]
        cancelled=stub.Countdown(stats.CountdownRequest(start=20), timeout=5)
        assert next(cancelled).value==20
        assert cancelled.cancel()
        with pytest.raises(grpc.RpcError) as e:
            list(stub.Countdown(stats.CountdownRequest(start=-1), timeout=2))
        assert e.value.code()==grpc.StatusCode.INVALID_ARGUMENT


def test_library_metadata_and_errors(endpoint):
    with grpc.insecure_channel(endpoint) as ch:
        stub=lib_grpc.LibraryServiceStub(ch)
        book,call=stub.GetBook.with_call(rpc.GetBookRequest(id=1), metadata=[('x-request-id','req-42')],timeout=2)
        assert book.title=='Solaris'
        assert dict(call.trailing_metadata())['x-request-id']=='req-42'
        for book_id,code in [(999,grpc.StatusCode.NOT_FOUND),(0,grpc.StatusCode.INVALID_ARGUMENT)]:
            with pytest.raises(grpc.RpcError) as e:
                stub.GetBook(rpc.GetBookRequest(id=book_id),timeout=2)
            assert e.value.code()==code
        assert [b.id for b in stub.ListBooks(rpc.ListBooksRequest(genre=lib.GENRE_FICTION),timeout=2)]==[1,4]
        with pytest.raises(grpc.RpcError) as e:
            stub.BuildReport(rpc.BuildReportRequest(),timeout=2)
        assert e.value.code()==grpc.StatusCode.UNAUTHENTICATED
        auth=[('authorization',f'Bearer {library_server.API_TOKEN}')]
        with pytest.raises(grpc.RpcError) as e:
            stub.BuildReport(rpc.BuildReportRequest(work_seconds=1),metadata=auth,timeout=.1)
        assert e.value.code()==grpc.StatusCode.DEADLINE_EXCEEDED
        assert stub.BuildReport(rpc.BuildReportRequest(),metadata=auth,timeout=2).total_books==4
        reflect=reflection_pb2_grpc.ServerReflectionStub(ch)
        response=next(reflect.ServerReflectionInfo(iter([reflection_pb2.ServerReflectionRequest(list_services='')]),timeout=2))
        assert 'library.v1.LibraryService' in [x.name for x in response.list_services_response.service]


def test_async_library(endpoint):
    async def get_books():
        async with grpc.aio.insecure_channel(endpoint) as ch:
            stub=lib_grpc.LibraryServiceStub(ch)
            results=await asyncio.gather(*(stub.GetBook(rpc.GetBookRequest(id=i),timeout=2) for i in [1,2,42]),return_exceptions=True)
            assert [b.title for b in results[:2]]==['Solaris','A Brief History of Time']
            assert results[2].code()==grpc.StatusCode.NOT_FOUND
    asyncio.run(get_books())
