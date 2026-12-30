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
  reg wclk = 0;
  reg rclk = 0;
  always #5 wclk = ~wclk;
  always #7 rclk = ~rclk;
  reg wrstn = 0, rrstn = 0, winc = 0, rinc = 0;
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
    .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc),
    .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref),
    .rdata(rdata_ref));
  TopModule #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (
    .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc),
    .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut),
    .rdata(rdata_dut));
  always @(negedge wclk or negedge rclk) begin
    #1 check;
  end
  initial begin
    wrstn = 0; rrstn = 0; winc = 0; rinc = 0; wdata = 0;
    #1 check;
    #24 wrstn = 1;
    #20 rrstn = 1;
  end
  initial begin
    integer i;
    for (i=0; i<420; i=i+1) begin
      @(negedge wclk);
      if (i < 45) begin
        winc = 1'b1;
      end else begin
        winc = (($urandom & 3) != 0);
      end
      wdata = i[7:0] ^ 8'ha5;
    end
  end
  initial begin
    integer j;
    for (j=0; j<300; j=j+1) begin
      @(negedge rclk);
      if (j < 5) rinc = 0;
      else if (j < 105) rinc = 1;
      else rinc = (($urandom & 3) != 0);
    end
  end
  initial begin
    #5000;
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
