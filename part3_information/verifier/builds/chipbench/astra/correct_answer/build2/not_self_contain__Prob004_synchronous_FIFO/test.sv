`timescale 1ns/1ps
module RefTest_fifo #(parameter WIDTH=8,DEPTH=16,WP=5,RP=7)(output reg done=0,output integer errors=0,output integer samples=0);
  reg clk = 0;
  reg rst_n = 0;
  reg winc = 0;
  reg rinc = 0;
  reg [WIDTH-1:0] wdata = 0;
  wire wfull_ref, wfull_dut;
  wire rempty_ref, rempty_dut;
  wire [WIDTH-1:0] rdata_ref, rdata_dut;
  reg checking=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h6a99b4ac;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) oracle (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) dut (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));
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
  task tick;
    begin
      #4; check(); clk=1; #1; check();
      #4; clk=0; #1; check();
    end
  endtask
  task reset_dut;
    begin
      rst_n=1; #1; rst_n=0; #1;
      checking=1; check();
      tick(); checking=1; tick();
      rst_n=1; #1; check();
    end
  endtask
  task short_reset;
    begin
      #1; rst_n=0; #1; check();
      #1; rst_n=1; #1; check();
    end
  endtask

reg read_seen=0;
always @(posedge clk or negedge rst_n)if(!rst_n)read_seen<=0;else if(rinc && !rempty_ref)read_seen<=1;

  initial begin
    reset_dut();

    winc=0;rinc=1;repeat(4)tick();
    for(i=0;i<10;i=i+1)begin
      rinc=0;winc=1;for(j=0;j<DEPTH+5;j=j+1)begin wdata=rng(0);tick();end
      rinc=1;repeat(DEPTH+3)begin wdata=rng(0);tick();end
      winc=0;repeat(DEPTH+5)tick();
      winc=1;rinc=1;repeat(DEPTH*3)begin wdata=rng(0);tick();end
      winc=0;repeat(DEPTH+2)tick();
    end
    for(i=0;i<2500;i=i+1)begin winc=rng(0);rinc=rng(0);wdata=rng(0);tick();if(i%283==0)begin winc=0;rinc=0;reset_dut();end end
    winc=0;rinc=1;repeat(DEPTH+5)tick();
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
 RefTest_fifo #(.WIDTH(9),.DEPTH(5),.WP(9),.RP(4)) d(done[3],e3,s3);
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
