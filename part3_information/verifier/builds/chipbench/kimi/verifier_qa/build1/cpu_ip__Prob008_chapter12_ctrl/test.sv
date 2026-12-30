`timescale 1ns/1ps
module tb;
reg rst;reg[31:0]excepttype_i,cp0_epc_i;reg si,sd,se,sm;wire[31:0]nr,nd;wire fr,fd;wire[5:0]sr,sdr;integer errors=0,samples=0,i;
RefModule refm(rst,excepttype_i,cp0_epc_i,si,sd,se,sm,nr,fr,sr);TopModule dut(rst,excepttype_i,cp0_epc_i,si,sd,se,sm,nd,fd,sdr);
initial begin for(i=0;i<3000;i=i+1)begin rst=($urandom%10)==0;excepttype_i=0;if(i%7==0)case($urandom%6)0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;default:excepttype_i=14;endcase cp0_epc_i=$urandom;{si,sd,se,sm}=$urandom;#1;samples=samples+1;if({fr,sr}!={fd,sdr})errors=errors+1;else if((rst||excepttype_i!=0)&&nr!==nd)errors=errors+1;end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
