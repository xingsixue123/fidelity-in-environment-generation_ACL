`timescale 1ns/1ps
module tb;reg clk=0,reset_n,inputReady;wire readM,rreadM;wire[15:0]address,raddress,num_inst,rnum,output_port,routput;
wire[15:0]data,rdata;reg[15:0]mem[0:255];integer errors=0,samples=0,i;always #5 clk=~clk;
TopModule dut(.readM(readM),.address(address),.data(data),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(num_inst),.output_port(output_port));
RefModule refm(.readM(rreadM),.address(raddress),.data(rdata),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(rnum),.output_port(routput));
assign data=inputReady&&readM?mem[address[7:0]]:16'bz;assign rdata=inputReady&&rreadM?mem[raddress[7:0]]:16'bz;
task check;begin #1;samples=samples+1;if({readM,address,num_inst,output_port}!=={rreadM,raddress,rnum,routput})errors=errors+1;
 if(refm.state!=0&&data!==rdata)errors=errors+1;end endtask
initial begin
 for(i=0;i<256;i=i+1)mem[i]=16'hf01d;
 mem[0]=16'h4005;mem[1]=16'h4103;mem[2]=16'h5610;mem[3]=16'hf6c0;mem[4]=16'h8d02;
 mem[5]=16'h4003;mem[34]=16'h0008;mem[6]=16'hf01c;mem[7]=16'h1102;mem[8]=16'h4163;
 mem[9]=16'h0501;mem[10]=16'h2c01;mem[11]=16'h3001;mem[12]=16'h900e;mem[14]=16'ha010;
 mem[16]=16'h4014;mem[17]=16'hf09a;mem[20]=16'hf81c;mem[21]=16'h4118;mem[22]=16'hf419;mem[24]=16'hf01d;
 reset_n=0;inputReady=0;@(negedge clk);check;reset_n=1;
 for(i=0;i<500;i=i+1)begin inputReady=($urandom%4!=0);if(i==400)reset_n=0;else if(i==402)reset_n=1;
  check;@(posedge clk);check;@(negedge clk);end $finish;end
initial begin #20000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
