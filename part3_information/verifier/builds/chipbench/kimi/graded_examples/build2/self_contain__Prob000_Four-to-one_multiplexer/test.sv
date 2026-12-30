`timescale 1ns/1ps
module tb;reg[1:0]d0,d1,d2,d3,sel;wire[1:0]mux_out,rmux;integer errors=0,samples=0,i,j,k,l,m;
TopModule dut(d0,d1,d2,d3,sel,mux_out);RefModule refm(d0,d1,d2,d3,sel,rmux);
initial begin for(i=0;i<4;i=i+1)for(j=0;j<4;j=j+1)for(k=0;k<4;k=k+1)for(l=0;l<4;l=l+1)for(m=0;m<4;m=m+1)begin
 d0=i;d1=j;d2=k;d3=l;sel=m;#1;samples=samples+1;if(mux_out!==rmux)errors=errors+1;end $finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
