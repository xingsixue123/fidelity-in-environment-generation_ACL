`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
  input wclk,
  input wenc,
  input [$clog2(DEPTH)-1:0] waddr,
  input [WIDTH-1:0] wdata,
  input rclk,
  input renc,
  input [$clog2(DEPTH)-1:0] raddr,
  output reg [WIDTH-1:0] rdata
);
  reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
  always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
  always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

module tb;
  reg wclk=0; always #5 wclk=~wclk;
  reg rclk=0; always #7 rclk=~rclk;
  reg wrstn,rrstn,winc,rinc; reg [7:0] wdata;
  wire wfull_r,rempty_r,wfull_d,rempty_d; wire [7:0] rdata_r,rdata_d;
  integer errors=0,samples=0,k;
  RefModule r(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),
    .wdata(wdata),.wfull(wfull_r),.rempty(rempty_r),.rdata(rdata_r));
  TopModule d(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),
    .wdata(wdata),.wfull(wfull_d),.rempty(rempty_d),.rdata(rdata_d));
  task check; begin #1; samples=samples+1;
    if({wfull_r,rempty_r,rdata_r}!=={wfull_d,rempty_d,rdata_d}) begin errors=errors+1;
      if(errors<8) $display("Mismatch time=%0t ref=%b%b%h dut=%b%b%h",$time,wfull_r,rempty_r,rdata_r,wfull_d,rempty_d,rdata_d); end
  end endtask
  always @(posedge wclk) check;
  always @(posedge rclk) check;

  initial begin
    wrstn=0; rrstn=0; winc=0; rinc=0; wdata=0;
    check;
    repeat(4) @(negedge wclk);
    @(negedge wclk); wrstn=1; rrstn=1;
    for(k=0;k<20;k=k+1) begin
      @(negedge wclk); winc=1; wdata=8'h20+k;
    end
    @(negedge wclk); winc=0;
    repeat(5) @(negedge rclk);
    for(k=0;k<20;k=k+1) begin @(negedge rclk); rinc=1; end
    @(negedge rclk); rinc=0;
    for(k=0;k<8000;k=k+1) begin
      @(negedge wclk); winc=$urandom; wdata=$urandom;
      @(negedge rclk); rinc=$urandom;
    end
    @(negedge wclk); wrstn=0; repeat(3) @(negedge wclk);
    @(negedge wclk); wrstn=1;
    repeat(10) @(negedge wclk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
