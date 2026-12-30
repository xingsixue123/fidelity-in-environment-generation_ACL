`timescale 1ns/1ps
module RefTest_fifo #(parameter WIDTH=8,DEPTH=16,WP=5,RP=7)(output reg done=0,output integer errors=0,output integer samples=0);
  reg wclk = 0;
  reg rclk = 0;
  reg wrstn = 0;
  reg rrstn = 0;
  reg winc = 0;
  reg rinc = 0;
  reg [WIDTH-1:0] wdata = 0;
  wire wfull_ref, wfull_dut;
  wire rempty_ref, rempty_dut;
  wire [WIDTH-1:0] rdata_ref, rdata_dut;
  reg checking=0;
  integer i,j,k,n;
  reg [31:0] seed=32'hcc623af3;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) oracle (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) dut (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (wfull_dut !== wfull_ref)) begin
          bad=1;
          if(errors<8) $display("wfull at %0t: expected %h, got %h", $time, wfull_ref, wfull_dut);
        end
        if ((1) && (rempty_dut !== rempty_ref)) begin
          bad=1;
          if(errors<8) $display("rempty at %0t: expected %h, got %h", $time, rempty_ref, rempty_dut);
        end
        if ((read_seen) && (rdata_dut !== rdata_ref)) begin
          bad=1;
          if(errors<8) $display("rdata at %0t: expected %h, got %h", $time, rdata_ref, rdata_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick; begin #2; check(); end endtask

integer nw,nr;
reg read_seen=0;
always #WP wclk=~wclk;
always #RP rclk=~rclk;
always @(posedge wclk or negedge wclk or posedge rclk or negedge rclk)begin #1;check();end
always @(posedge rclk or negedge rrstn)if(!rrstn)read_seen<=0;else if(rinc && !rempty_ref)read_seen<=1;
task write_step(input en,input [WIDTH-1:0] value);
 begin @(negedge wclk);#2;winc=en;wdata=value;end
endtask
task read_step(input en);
 begin @(negedge rclk);#2;rinc=en;end
endtask
task reset_both;
 begin
  winc=0;rinc=0;wrstn=1;rrstn=1;#2;wrstn=0;rrstn=0;#2;check();
  repeat(4)@(negedge wclk);#2;wrstn=1;
  repeat(3)@(negedge rclk);#2;rrstn=1;
 end
endtask

  initial begin
    checking=1;

    reset_both();
    for(i=0;i<7;i=i+1)begin
      for(j=0;j<DEPTH+6;j=j+1)write_step(1,rng(0));write_step(0,0);
      repeat(6)read_step(0);
      for(j=0;j<DEPTH+6;j=j+1)read_step(1);read_step(0);
      repeat(6)write_step(0,0);
    end
    fork
      begin for(nw=0;nw<2000;nw=nw+1)write_step((nw%53<34),nw*137+17);write_step(0,0);end
      begin for(nr=0;nr<1500;nr=nr+1)read_step((nr%47<33));read_step(0);end
    join
    repeat(DEPTH+8)read_step(1);read_step(0);
    reset_both();
    fork
      begin for(nw=0;nw<600;nw=nw+1)write_step(nw%5!=0,nw*29+91);write_step(0,0);end
      begin for(nr=0;nr<600;nr=nr+1)read_step(nr%7!=0);read_step(0);end
    join
    repeat(DEPTH+8)read_step(1);read_step(0);repeat(8)write_step(0,0);
    done=1;
  end
endmodule

module tb;
 wire [3:0] done;
 wire [31:0] e0,e1,e2,e3,s0,s1,s2,s3;
 integer errors,samples;
 RefTest_fifo #(.WIDTH(8),.DEPTH(16)) a(done[0],e0,s0);
 RefTest_fifo #(.WIDTH(3),.DEPTH(4),.WP(7),.RP(5)) b(done[1],e1,s1);
 RefTest_fifo #(.WIDTH(13),.DEPTH(32),.WP(4),.RP(9)) c(done[2],e2,s2);
 RefTest_fifo #(.WIDTH(9),.DEPTH(8),.WP(9),.RP(4)) d(done[3],e3,s3);
 initial begin wait(&done);#2;$finish;end
 initial begin #10000000;$display("TIMEOUT");$finish;end
 final begin
  errors=e0+e1+e2+e3; samples=s0+s1+s2+s3;
  if(done!==4'b1111)errors=errors+1;
  $display("Mismatches: %0d in %0d samples",errors,samples);
 end
endmodule

// The prompt supplies this external module; candidates are told not to define it.
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(
 input wclk,input wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
 input rclk,input renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
 always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
 always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
