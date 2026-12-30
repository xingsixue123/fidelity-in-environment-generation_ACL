`timescale 1ps/1ps
module tb;
  logic rst; logic [31:0] excepttype_i,cp0_epc_i; logic stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem;
  wire [31:0] new_pc,rnew_pc; wire flush,rflush; wire [5:0] stall,rstall;
  integer errors=0,samples=0,k; logic [31:0] ex[0:6];
  RefModule refm(rst,excepttype_i,cp0_epc_i,stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem,new_pc,flush,stall);
  TopModule dut(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(rnew_pc),.flush(rflush),.stall(rstall));
  task check; begin #1;samples=samples+1;if({new_pc,flush,stall}!=={rnew_pc,rflush,rstall})errors=errors+1;end endtask
  initial begin
    ex[0]=0;ex[1]=1;ex[2]=8;ex[3]=10;ex[4]=12;ex[5]=13;ex[6]=14;
    rst=1;excepttype_i=0;cp0_epc_i=$urandom;{stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=0;check;
    rst=0;
    for(k=0;k<7;k=k+1)begin excepttype_i=ex[k];check;end
    for(k=0;k<2000;k=k+1)begin rst=$urandom_range(0,9)==0;excepttype_i=ex[$urandom_range(0,6)];cp0_epc_i=$urandom;{stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=$urandom;check;end
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
