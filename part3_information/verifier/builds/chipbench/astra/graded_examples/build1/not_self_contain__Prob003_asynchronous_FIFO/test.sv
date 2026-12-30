`timescale 1ns/1ps
module Ref_Test_FIFO #(parameter WIDTH=8, DEPTH=16)(output integer errors=0, samples=0, output reg completed=0);
reg wclk=0;
reg rclk=0;
reg wrstn=0;
reg rrstn=0;
reg winc=0;
reg rinc=0;
reg [WIDTH-1:0] wdata=0;
wire wfull_ref, wfull_dut;
wire rempty_ref, rempty_dut;
wire [WIDTH-1:0] rdata_ref, rdata_dut;

integer i,j,k;
reg checking=0;
reg [31:0] rng=32'hb1657a29;
function [31:0] random_word;
 begin rng=rng ^ (rng<<13); rng=rng ^ (rng>>17); rng=rng ^ (rng<<5); random_word=rng; end
endfunction
RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) oracle (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) candidate (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));
integer time_step=0;
task step; begin
 #1; time_step=time_step+1;
 if(time_step%3==0) wclk=~wclk;
 if(time_step%5==0) rclk=~rclk;
 #1;check;
end endtask
task check;
 begin
   if (checking) begin
     samples=samples+1;
     if ((wfull_ref !== wfull_dut) || (rempty_ref !== rempty_dut) || ((^rdata_ref !== 1'bx) && (rdata_ref !== rdata_dut))) begin
       if(errors<5) $display("Mismatch at %0t", $time);
       errors=errors+1;
     end
   end
 end
endtask

initial begin
checking=1;
wrstn=1;rrstn=1;#1;wrstn=0;rrstn=0;repeat(50) step;checking=1;check;
wrstn=1;repeat(9) step;rrstn=1;
winc=0;rinc=1;repeat(100) step;
winc=1;rinc=0;repeat(400) begin if(!wclk) wdata=random_word();step;end
winc=0;rinc=1;repeat(500) step;
for(i=0;i<7000;i=i+1) begin
 if(!wclk) begin winc=(i%900<300)?1:(i%900<600)?0:random_word();wdata=random_word();end
 if(!rclk) rinc=(i%900<300)?0:(i%900<600)?1:random_word();
 step;
end
winc=0;rinc=0;wrstn=0;rrstn=0;#1;check;repeat(50) step;
rrstn=1;repeat(11) step;wrstn=1;
winc=1;repeat(400) begin if(!wclk) wdata=random_word();step;end
winc=0;rinc=1;repeat(500) step;
completed=1;
end
initial begin #100000000; $display("TIMEOUT"); $finish; end
endmodule
module tb;
wire done0;wire [31:0] errors0,samples0;
Ref_Test_FIFO #(.WIDTH(8),.DEPTH(16)) test0(.completed(done0),.errors(errors0),.samples(samples0));
wire done1;wire [31:0] errors1,samples1;
Ref_Test_FIFO #(.WIDTH(5),.DEPTH(4)) test1(.completed(done1),.errors(errors1),.samples(samples1));
wire done2;wire [31:0] errors2,samples2;
Ref_Test_FIFO #(.WIDTH(13),.DEPTH(8)) test2(.completed(done2),.errors(errors2),.samples(samples2));
initial begin wait(done0 && done1 && done2);#1;$finish;end
final $display("Mismatches: %0d in %0d samples",(errors0+errors1+errors2)+((done0 && done1 && done2)?0:1),samples0+samples1+samples2);
endmodule
// Provided interface from the task; intentionally uninitialized, with registered reads.
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
 input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
 input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] memory[0:DEPTH-1];
 always @(posedge wclk) if(wenc) memory[waddr]<=wdata;
 always @(posedge rclk) if(renc) rdata<=memory[raddr];
endmodule

