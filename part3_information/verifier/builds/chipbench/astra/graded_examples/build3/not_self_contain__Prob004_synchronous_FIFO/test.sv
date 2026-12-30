`timescale 1ns/1ps
module Tb_FIFO_case #(parameter WIDTH=8,DEPTH=16,WH=5,RH=7)(output reg done=0,output integer errors=0,output integer samples=0);
reg clk=0,rst_n=1;
 reg winc=0,rinc=0;reg [WIDTH-1:0] wdata=0;
 wire full_ref,full_dut,empty_ref,empty_dut;
 wire [WIDTH-1:0] data_ref,data_dut;
 reg checking=0,data_known=0;
 integer phase=4;
 reg [31:0] wrng=32'h12345ace,rrng=32'hb981f32a;
RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) reference(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(full_ref),.rempty(empty_ref),.rdata(data_ref));
TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) candidate(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(full_dut),.rempty(empty_dut),.rdata(data_dut));
always #(WH)clk=~clk;
 task check;
  begin
   if(checking)begin
    samples=samples+1;
    if({full_dut,empty_dut}!=={full_ref,empty_ref} || (data_known&&(data_dut!==data_ref)))begin
     errors=errors+1;
     if(errors<=6)$display("FIFO W=%0d D=%0d t=%0t mismatch flags=%b%b/%b%b data=%h/%h",WIDTH,DEPTH,$time,full_dut,empty_dut,full_ref,empty_ref,data_dut,data_ref);
    end
   end
  end
 endtask

 always @(negedge clk)begin
  #0.1;
  wrng=wrng^(wrng<<13);wrng=wrng^(wrng>>17);wrng=wrng^(wrng<<5);
  wdata=wrng;
  winc=(!rst_n)?0:((phase==0||phase==2)?1:((phase==3)?wrng[2]:0));
 end
 always @(negedge clk)begin
  #0.1;
  rrng=rrng^(rrng<<13);rrng=rrng^(rrng>>17);rrng=rrng^(rrng<<5);
  rinc=(!rst_n)?0:((phase==1||phase==2)?1:((phase==3)?rrng[7]:0));
 end
 always @(posedge clk)begin
  if(!rst_n)data_known<=0;
  else if(rinc&&!empty_ref)data_known<=1;
 end
always @(posedge clk or negedge clk)begin #1;check();end
initial begin

 #1;rst_n=0;#31;checking=1;check();#2;rst_n=1;
 repeat(3)begin
  phase=0;repeat(DEPTH+10)@(negedge clk);
  phase=1;repeat(DEPTH+10)@(negedge clk);
  phase=2;repeat(DEPTH*4+17)@(negedge clk);
  phase=0;repeat(DEPTH+5)@(negedge clk);
  phase=2;repeat(DEPTH*4+17)@(negedge clk);
  phase=3;repeat(700)@(negedge clk);
 end
 phase=4;repeat(3)@(negedge clk);#1;rst_n=0;#2;check();#27;rst_n=1;
 phase=0;repeat(DEPTH+5)@(negedge clk);phase=1;repeat(DEPTH+5)@(negedge clk);
 phase=4;repeat(5)@(negedge clk);#2;check();done=1;
end
endmodule
module tb;
wire [2:0] done;
wire [31:0] e0,e1,e2,n0,n1,n2;
Tb_FIFO_case #(.WIDTH(8),.DEPTH(16),.WH(5),.RH(7)) c0(.done(done[0]),.errors(e0),.samples(n0));
Tb_FIFO_case #(.WIDTH(13),.DEPTH(7),.WH(7),.RH(5)) c1(.done(done[1]),.errors(e1),.samples(n1));
Tb_FIFO_case #(.WIDTH(5),.DEPTH(4),.WH(3),.RH(11)) c2(.done(done[2]),.errors(e2),.samples(n2));
initial begin wait(&done);#2;$finish;end
initial begin #20000000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",e0+e1+e2,n0+n1+n2);
endmodule

// Harness-supplied RAM required by the FIFO prompts. Deliberately uninitialized.
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(
 input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
 input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
 always @(posedge wclk) if(wenc)RAM_MEM[waddr]<=wdata;
 always @(posedge rclk) if(renc)rdata<=RAM_MEM[raddr];
endmodule
