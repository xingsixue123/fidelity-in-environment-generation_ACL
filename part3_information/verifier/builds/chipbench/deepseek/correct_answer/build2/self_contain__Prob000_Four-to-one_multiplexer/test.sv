`timescale 1ns/1ps
module tb;

  reg [1:0] d0;
  reg [1:0] d1;
  reg [1:0] d2;
  reg [1:0] d3;
  reg [1:0] sel;
  wire [1:0] mux_out_ref, mux_out_dut;

  integer errors = 0;
  integer samples = 0;

  task check;
    begin
      samples = samples + 1;
      if ({mux_out_ref} !== {mux_out_dut}) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {mux_out_ref}, {mux_out_dut});
      end
    end
  endtask

  RefModule ref_module (
      .d0(d0),
      .d1(d1),
      .d2(d2),
      .d3(d3),
      .sel(sel),
      .mux_out(mux_out_ref)
  );
  TopModule dut (
      .d0(d0),
      .d1(d1),
      .d2(d2),
      .d3(d3),
      .sel(sel),
      .mux_out(mux_out_dut)
  );

  initial begin
    d0 = 0;
    d1 = 0;
    d2 = 0;
    d3 = 0;
    sel = 0;
    begin : stim_blk
      integer i;
      for (i = 0; i < 4; i = i + 1) begin
        sel = i[1:0];
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00;
        #1; check;
      end
      repeat (300) begin
        {d0, d1, d2, d3, sel} = $urandom;
        #1; check;
      end
    end
    $finish;
  end

  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
