`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
 input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
 input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata
);
 reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
 always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
 always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule
module tb;
  localparam WIDTH = 8;
  localparam DEPTH = 16;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n = 0, winc = 0, rinc = 0;
  reg [WIDTH-1:0] wdata = 0;
  wire wfull_ref, rempty_ref, wfull_dut, rempty_dut;
  wire [WIDTH-1:0] rdata_ref, rdata_dut;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({wfull_ref, rempty_ref, rdata_ref} !== {wfull_dut, rempty_dut, rdata_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule #(.WIDTH(WIDTH), .DEPTH(DEPTH)) gold (
    .clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
    .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (
    .clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
    .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));
  initial begin
    integer i;
    winc = 0; rinc = 0; wdata = 0;
    #1 check;
    @(negedge clk); rst_n = 1;
    @(negedge clk); #1 check;
    for (i=0; i<600; i=i+1) begin
      @(negedge clk);
      if (i < 30) begin winc = 1; rinc = 0; end
      else if (i < 80) begin winc = 0; rinc = 1; end
      else begin winc = (($urandom & 3) != 0); rinc = (($urandom & 3) != 0); end
      wdata = ($urandom ^ i);
      #1 check;
    end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
