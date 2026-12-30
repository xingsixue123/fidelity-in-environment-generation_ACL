`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  reg [7:0] A;
  reg [7:0] B;
  reg vld_in;
  wire [15:0] lcm_out_ref, lcm_out_dut;
  wire [7:0] mcd_out_ref, mcd_out_dut;
  wire vld_out_ref, vld_out_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({lcm_out_ref, mcd_out_ref, vld_out_ref} !== {lcm_out_dut, mcd_out_dut, vld_out_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {lcm_out_ref, mcd_out_ref, vld_out_ref}, {lcm_out_dut, mcd_out_dut, vld_out_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .A(A),
      .B(B),
      .vld_in(vld_in),
      .lcm_out(lcm_out_ref),
      .mcd_out(mcd_out_ref),
      .vld_out(vld_out_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst_n(rst_n),
      .A(A),
      .B(B),
      .vld_in(vld_in),
      .lcm_out(lcm_out_dut),
      .mcd_out(mcd_out_dut),
      .vld_out(vld_out_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    A = 0;
    B = 0;
    vld_in = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer c, k;
      reg [7:0] av [0:9];
      reg [7:0] bv [0:9];
      av[0] = 8'd0;   bv[0] = 8'd0;
      av[1] = 8'd0;   bv[1] = 8'd5;
      av[2] = 8'd5;   bv[2] = 8'd0;
      av[3] = 8'd6;   bv[3] = 8'd4;
      av[4] = 8'd12;  bv[4] = 8'd18;
      av[5] = 8'd7;   bv[5] = 8'd13;
      av[6] = 8'd255; bv[6] = 8'd1;
      av[7] = 8'd255; bv[7] = 8'd2;
      av[8] = 8'd128; bv[8] = 8'd64;
      av[9] = 8'd250; bv[9] = 8'd7;
      vld_in <= 0;
      for (c = 0; c < 10; c = c + 1) begin
        @(negedge clk);
        A <= av[c];
        B <= bv[c];
        vld_in <= 1;
        @(negedge clk);
        vld_in <= 0;
        for (k = 0; k < 400; k = k + 1) @(negedge clk);
      end
      repeat (20) @(negedge clk);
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
