`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg [1:0] d0;
  reg [1:0] d1;
  reg [1:0] d2;
  reg [1:0] d3;
  reg [1:0] sel;
  wire [1:0] mux_out_ref;
  wire [1:0] mux_out_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [1:0] ref_vec = {mux_out_ref};
  wire [1:0] dut_vec = {mux_out_dut};

  RefModule r (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
  TopModule d (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

  task check;
    begin
      if (checking) begin
        samples = samples + 1;
        if (ref_vec !== dut_vec) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h", $time, ref_vec, dut_vec);
        end
      end
    end
  endtask

  always @(posedge clk) begin #1; check; end

  initial begin
    d0 = 0;
    d1 = 0;
    d2 = 0;
    d3 = 0;
    sel = 0;
    #1 checking = 1;
    @(negedge clk);
    for (i = 0; i < 1024; i = i + 1) begin
      d0 = i[1:0]; d1 = i[3:2]; d2 = i[5:4]; d3 = i[7:6]; sel = i[9:8];
      @(negedge clk);
    end

    @(negedge clk); #1 checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
