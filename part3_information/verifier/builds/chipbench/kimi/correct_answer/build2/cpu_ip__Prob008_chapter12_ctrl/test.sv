`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst=1; reg [31:0] excepttype_i=0,cp0_epc_i=0; reg stallreq_from_if=0,stallreq_from_id=0,stallreq_from_ex=0,stallreq_from_mem=0;
  wire [31:0] new_pc,rnew_pc; wire flush,rflush; wire [5:0] stall,rstall;
  integer errors=0,samples=0,i; reg [31:0] ex[0:7];
  RefModule refm(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(rnew_pc),.flush(rflush),.stall(rstall));
  TopModule dut(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc),.flush(flush),.stall(stall));
  always @(negedge clk) begin samples=samples+1; if({new_pc,flush,stall}!=={rnew_pc,rflush,rstall}) errors=errors+1; end
  initial begin
    ex[0]=0;ex[1]=1;ex[2]=8;ex[3]=10;ex[4]=12;ex[5]=13;ex[6]=14;ex[7]=32'h1234;
    @(posedge clk); rst<=0;
    for(i=0;i<8;i=i+1) begin @(posedge clk); excepttype_i<=ex[i]; cp0_epc_i<=32'hdeadbeef; {stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}<=4'hf; end
    for(i=0;i<300;i=i+1) begin @(posedge clk); rst<=$urandom_range(0,15)==0; excepttype_i<=($urandom_range(0,3)==0)?ex[$urandom_range(0,7)]:0; cp0_epc_i<=$urandom; {stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}<=$urandom; end
    repeat(2) @(posedge clk); $finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #100000; $display("TIMEOUT"); $finish; end
endmodule
