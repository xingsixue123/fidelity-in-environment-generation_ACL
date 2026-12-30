`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
  input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
  input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
  reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
  always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
  always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, winc, rinc;
  reg [7:0] wdata;
  wire ref_wfull, ref_rempty, dut_wfull, dut_rempty;
  wire [7:0] ref_rdata, dut_rdata;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
              .wfull(ref_wfull), .rempty(ref_rempty), .rdata(ref_rdata));
  TopModule d(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
              .wfull(dut_wfull), .rempty(dut_rempty), .rdata(dut_rdata));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({ref_wfull, ref_rempty, ref_rdata} !== {dut_wfull, dut_rempty, dut_rdata}) begin
          if (errors < 10) $display("MISMATCH at %0t: inc=%b/%b ref=%b/%b/%h dut=%b/%b/%h",
            $time, winc, rinc, ref_wfull, ref_rempty, ref_rdata, dut_wfull, dut_rempty, dut_rdata);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; winc = 0; rinc = 0; wdata = 0;
    repeat (3) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    // Fill
    for (i = 0; i < 24; i = i + 1) begin
      @(posedge clk); winc <= 1; rinc <= 0; wdata <= 8'h40 + i[7:0];
    end
    @(posedge clk); winc <= 0;
    repeat (3) @(posedge clk);
    // Drain
    for (i = 0; i < 24; i = i + 1) begin
      @(posedge clk); winc <= 0; rinc <= 1;
    end
    @(posedge clk); rinc <= 0;
    repeat (3) @(posedge clk);
    // Simultaneous read/write and random pressure
    for (i = 0; i < 500; i = i + 1) begin
      @(posedge clk);
      winc <= ($urandom % 4 != 0);
      rinc <= ($urandom % 4 != 0);
      wdata <= $urandom;
    end
    @(posedge clk); winc <= 0; rinc <= 0;
    repeat (10) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
