`timescale 1ns/1ps
module tb;
reg rst;reg[31:0]excepttype_i,cp0_epc_i;reg stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem;
wire[31:0]new_pc,rnew_pc;wire flush,rflush;wire[5:0]stall,rstall;integer errors=0,samples=0,i;
TopModule dut(rst,excepttype_i,cp0_epc_i,stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem,new_pc,flush,stall);
RefModule refm(rst,excepttype_i,cp0_epc_i,stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem,rnew_pc,rflush,rstall);
initial begin
 for(i=0;i<2000;i=i+1)begin rst=$urandom;cp0_epc_i=$urandom;
  {stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=$urandom;
  case(i%18)0:excepttype_i=0;1:excepttype_i=1;2:excepttype_i=8;3:excepttype_i=10;4:excepttype_i=12;5:excepttype_i=13;6:excepttype_i=14;default:excepttype_i=$urandom;endcase
  #1;samples=samples+1;if({new_pc,flush,stall}!=={rnew_pc,rflush,rstall})errors=errors+1;
 end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
