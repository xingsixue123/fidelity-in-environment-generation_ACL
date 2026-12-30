`timescale 1ns/1ps
module Tb_FIFO_case #(parameter WIDTH=8,DEPTH=16,WH=5,RH=7)(output reg done=0,output integer errors=0,output integer samples=0);
reg wclk=0,rclk=0,wrstn=1,rrstn=1;
 reg winc=0,rinc=0;reg [WIDTH-1:0] wdata=0;
 wire full_ref,full_dut,empty_ref,empty_dut;
 wire [WIDTH-1:0] data_ref,data_dut;
 reg checking=0,data_known=0;
 integer phase=4;
 reg [31:0] wrng=32'h12345ace,rrng=32'hb981f32a;
RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) reference(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(full_ref),.rempty(empty_ref),.rdata(data_ref));
TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) candidate(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(full_dut),.rempty(empty_dut),.rdata(data_dut));
always #(WH) wclk=~wclk;
initial begin #2;forever #(RH)rclk=~rclk;end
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

 always @(negedge wclk)begin
  #0.1;
  wrng=wrng^(wrng<<13);wrng=wrng^(wrng>>17);wrng=wrng^(wrng<<5);
  wdata=wrng;
  winc=(!wrstn||!rrstn)?0:((phase==0||phase==2)?1:((phase==3)?wrng[2]:0));
 end
 always @(negedge rclk)begin
  #0.1;
  rrng=rrng^(rrng<<13);rrng=rrng^(rrng>>17);rrng=rrng^(rrng<<5);
  rinc=(!wrstn||!rrstn)?0:((phase==1||phase==2)?1:((phase==3)?rrng[7]:0));
 end
 always @(posedge rclk)begin
  if(!wrstn||!rrstn)data_known<=0;
  else if(rinc&&!empty_ref)data_known<=1;
 end
always @(posedge wclk or negedge wclk or posedge rclk or negedge rclk)begin #1;check();end
initial begin

 #1;wrstn=0;rrstn=0;#31;checking=1;check();#2;wrstn=1;#4;rrstn=1;
 repeat(3)begin
  phase=0;repeat(DEPTH+10)@(negedge wclk);
  phase=1;repeat(DEPTH+14)@(negedge rclk);
  phase=2;repeat(220)@(negedge wclk);
  phase=3;repeat(240)@(negedge rclk);
 end
 phase=4;repeat(12)@(negedge wclk);#1;wrstn=0;rrstn=0;#2;check();#27;wrstn=1;rrstn=1;
 phase=0;repeat(DEPTH+12)@(negedge wclk);phase=1;repeat(DEPTH+15)@(negedge rclk);
 // Quiesce at nonzero pointer positions, then reset each domain separately.
 phase=4;repeat(10)@(negedge rclk);#1;wrstn=0;#2;check();repeat(4)@(negedge rclk);
 rrstn=0;#19;wrstn=1;#4;rrstn=1;
 phase=0;repeat(DEPTH+9)@(negedge wclk);phase=1;repeat(DEPTH+12)@(negedge rclk);
 phase=4;repeat(10)@(negedge wclk);#1;rrstn=0;#2;check();repeat(4)@(negedge wclk);
 wrstn=0;#23;rrstn=1;#4;wrstn=1;
 phase=0;repeat(DEPTH+10)@(negedge wclk);phase=1;repeat(DEPTH+12)@(negedge rclk);
 phase=4;repeat(8)@(negedge rclk);#2;check();done=1;
end
endmodule
module tb;
wire [2:0] done;
wire [31:0] e0,e1,e2,n0,n1,n2;
Tb_FIFO_case #(.WIDTH(8),.DEPTH(16),.WH(5),.RH(7)) c0(.done(done[0]),.errors(e0),.samples(n0));
Tb_FIFO_case #(.WIDTH(13),.DEPTH(4),.WH(7),.RH(5)) c1(.done(done[1]),.errors(e1),.samples(n1));
Tb_FIFO_case #(.WIDTH(5),.DEPTH(32),.WH(3),.RH(11)) c2(.done(done[2]),.errors(e2),.samples(n2));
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
