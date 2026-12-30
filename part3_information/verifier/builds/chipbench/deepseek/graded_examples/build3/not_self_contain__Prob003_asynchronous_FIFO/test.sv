`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
  input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
  input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
  reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
  always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
  always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

module tb;
  reg wclk = 0;
  reg rclk = 0;
  always #5 wclk = ~wclk;
  always #7 rclk = ~rclk;
  reg wrstn, rrstn, winc, rinc;
  reg [7:0] wdata;
  wire ref_wfull, ref_rempty, dut_wfull, dut_rempty;
  wire [7:0] ref_rdata, dut_rdata;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;
  reg wrstn_q, rrstn_q;

  RefModule r(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
              .winc(winc), .rinc(rinc), .wdata(wdata),
              .wfull(ref_wfull), .rempty(ref_rempty), .rdata(ref_rdata));
  TopModule d(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
              .winc(winc), .rinc(rinc), .wdata(wdata),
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
  always @(posedge wclk) begin #1; chk; end
  always @(posedge rclk) begin #1; chk; end

  initial begin
    wrstn = 0; rrstn = 0; winc = 0; rinc = 0; wdata = 0;
    repeat (4) @(posedge wclk);
    repeat (4) @(posedge rclk);
    @(posedge wclk); wrstn <= 1;
    @(posedge rclk); rrstn <= 1;
    repeat (6) @(posedge wclk);
    repeat (6) @(posedge rclk);
    check_en = 1;
    // Fill the FIFO
    for (i = 0; i < 24; i = i + 1) begin
      @(posedge wclk); winc <= 1; rinc <= 0; wdata <= 8'h80 + i[7:0];
    end
    @(posedge wclk); winc <= 0;
    repeat (6) @(posedge rclk);
    // Drain the FIFO
    for (i = 0; i < 24; i = i + 1) begin
      @(posedge rclk); rinc <= 1; winc <= 0;
    end
    @(posedge rclk); rinc <= 0;
    repeat (6) @(posedge wclk);
    // Random independent-domain traffic
    fork
      begin
        for (i = 0; i < 400; i = i + 1) begin
          @(posedge wclk); winc <= ($urandom % 4 != 0); wdata <= $urandom;
        end
        @(posedge wclk); winc <= 0;
      end
      begin
        for (i = 0; i < 400; i = i + 1) begin
          @(posedge rclk); rinc <= ($urandom % 4 != 0);
        end
        @(posedge rclk); rinc <= 0;
      end
    join
    repeat (20) @(posedge wclk);
    repeat (20) @(posedge rclk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
