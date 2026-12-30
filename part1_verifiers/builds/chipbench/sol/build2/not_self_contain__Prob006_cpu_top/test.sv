`timescale 1ns/1ps
module tb;
reg clk=0;always #5 clk=~clk;
reg reset_n=0,inputReady=1;
wire readM_r,readM_c;
wire [15:0] address_r,address_c,num_inst_r,num_inst_c,output_port_r,output_port_c;
tri [15:0] data_r,data_c;
reg [15:0] mem[0:255];integer k,t;integer errors=0,samples=0;
assign data_r=readM_r?mem[address_r[7:0]]:16'bz;
assign data_c=readM_c?mem[address_c[7:0]]:16'bz;
RefModule r(.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.readM(readM_r),.address(address_r),.data(data_r),.num_inst(num_inst_r),.output_port(output_port_r));
TopModule dut(.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.readM(readM_c),.address(address_c),.data(data_c),.num_inst(num_inst_c),.output_port(output_port_c));
task check;begin
 samples=samples+1;
 if({readM_r,address_r,num_inst_r,output_port_r,data_r} !== {readM_c,address_c,num_inst_c,output_port_c,data_c}) errors=errors+1;
end endtask
always @(posedge clk) if(reset_n && !readM_r && data_r!==16'bz) mem[address_r[7:0]]<=data_r;
initial begin
 for(k=0;k<256;k=k+1) mem[k]=16'hf01d;
 mem[0]=16'h4105; // R1=5
 mem[1]=16'h4203; // R2=3
 mem[2]=16'hf6c0; // R3=R1+R2
 mem[3]=16'hfc1c; // display R3
 mem[4]=16'hfd01; // R0=R3-R1
 mem[5]=16'h8314; // store R3 at R0+20
 mem[6]=16'h7214; // load R2 at R0+20
 mem[7]=16'hf81c; // display R2
 mem[8]=16'h1b02; // branch to 10
 mem[9]=16'h4063; // skipped
 mem[10]=16'hf01c; // display R0
 mem[11]=16'hf01d; // halt
 #2;check();reset_n=1;#1;check();
 for(t=0;t<160;t=t+1) begin @(negedge clk);inputReady=(t%5)!=1;@(posedge clk);#1;check();end
 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
