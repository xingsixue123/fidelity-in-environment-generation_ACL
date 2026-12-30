`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst; reg [31:0] excepttype_i,cp0_epc_i; reg stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem;
  wire [31:0] new_pc,rnew_pc; wire flush,rflush; wire [5:0] stall,rstall;
  integer errors=0,samples=0,i;
  RefModule refdut(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(rnew_pc),.flush(rflush),.stall(rstall)); TopModule dut(.*);
  task check; begin #1; samples=samples+1; if({new_pc,flush,stall} !== {rnew_pc,rflush,rstall}) errors=errors+1; end endtask
  initial begin
    rst=1;excepttype_i=0;cp0_epc_i=32'h1234;{stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=0;check;
    rst=0; for(i=0;i<16;i=i+1) begin excepttype_i=i;check;end
    excepttype_i=0; for(i=0;i<16;i=i+1) begin {stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=i;check;end
    for(i=0;i<300;i=i+1) begin rst=$urandom_range(0,7)==0;excepttype_i=$urandom;cp0_epc_i=$urandom;{stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=$urandom;check;end
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000; $display("TIMEOUT"); $finish; end
endmodule
