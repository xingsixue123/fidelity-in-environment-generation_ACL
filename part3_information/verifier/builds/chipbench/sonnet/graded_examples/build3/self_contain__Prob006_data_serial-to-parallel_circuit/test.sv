`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg        rst_n;
  reg        valid_a;
  reg        data_a;
  wire       ready_ref, vb_ref, ready_dut, vb_dut;
  wire [5:0] db_ref, db_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                   .ready_a(ready_ref), .valid_b(vb_ref), .data_b(db_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                   .ready_a(ready_dut), .valid_b(vb_dut), .data_b(db_dut));

  integer errors  = 0;
  integer samples = 0;

  function automatic bit same(input [7:0] r, input [7:0] d);
    integer i;
    begin
      same = 1'b1;
      for (i = 0; i < 8; i = i + 1)
        if ((r[i] === 1'b0 || r[i] === 1'b1) && r[i] !== d[i]) same = 1'b0;
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same({ready_ref, vb_ref, db_ref}, {ready_dut, vb_dut, db_dut})) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b va=%b da=%b ref(r,v,d)=%b %b %b dut=%b %b %b", $time, rst_n, valid_a, data_a,
                   ready_ref, vb_ref, db_ref, ready_dut, vb_dut, db_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  // one clock cycle of stimulus: wait for the edge, then drive inputs at +2
  task automatic step(input r, input v, input d);
    begin
      @(posedge clk); #2;
      rst_n = r; valid_a = v; data_a = d;
    end
  endtask

  // asynchronous reset pulse that does not cover any clock edge (low at +2 .. +6)
  task automatic glitch(input v, input d);
    begin
      @(posedge clk); #2;
      valid_a = v; data_a = d; rst_n = 1'b0;
      #4 rst_n = 1'b1;
    end
  endtask

  // n bits, bit i of x (LSB first = first received), all valid
  task automatic bits(input [63:0] x, input integer n);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) step(1'b1, 1'b1, x[i]);
    end
  endtask

  // n bits of x, bit i valid iff vm[i]; invalid slots carry junk data
  task automatic bitsv(input [63:0] x, input [63:0] vm, input integer n);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) step(1'b1, vm[i], vm[i] ? x[i] : ~x[i]);
    end
  endtask

  task automatic idle(input integer n, input d);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) step(1'b1, 1'b0, d);
    end
  endtask

  reg [31:0] seed = 32'h5EED_0006;
  integer k, j, w, v, p, run, dens;
  reg [31:0] rnd;
  reg [63:0] big;

  initial begin
    rst_n = 1'b0; valid_a = 1'b1; data_a = 1'b1;
    step(1'b0, 1'b1, 1'b1); step(1'b0, 1'b0, 1'b0); step(1'b0, 1'b1, 1'b0);

    // release with valid data presented from the very first cycle: the bit presented while ready_a=0 is lost
    bits(64'hFFFF_FFFF_FFFF_FFFF, 3); idle(2, 1'b0);
    step(1'b0, 1'b1, 1'b1);
    bits(64'hA5A5_A5A5_A5A5_A5A5, 20); idle(3, 1'b0);
    // every word value, back to back, valid every cycle
    for (w = 0; w < 64; w = w + 1) bits(w, 6);
    idle(3, 1'b1);
    for (w = 63; w >= 0; w = w - 1) bits(w, 6);
    // every word value, each preceded by a reset and an idle cycle after release
    for (w = 0; w < 64; w = w + 1) begin
      step(1'b0, 1'b1, w[0]);
      step(1'b1, 1'b0, 1'b0);          // ready_a rises at this cycle's edge
      step(1'b1, 1'b0, 1'b1);
      bits(w, 6);
      idle(2, w[3]);
    end
    // same, but with valid data presented in the first cycle after release (must be dropped)
    for (w = 0; w < 64; w = w + 1) begin
      step(1'b0, 1'b1, ~w[0]);
      step(1'b1, 1'b1, ~w[0]);         // first edge after release: ready_a=0 -> not received
      bits(w, 6);
      idle(2, w[2]);
    end
    // gaps: several words with 256 valid masks (junk data in the invalid slots)
    for (w = 0; w < 64; w = w + 7) begin
      for (v = 0; v < 256; v = v + 1) begin
        step(1'b0, 1'b0, 1'b0); step(1'b1, 1'b0, 1'b0);
        big = {w[5:0], w[5:0], w[1:0]};                       // 14 data bits
        bitsv(big, {6'h3F, v[7:0]}, 14);                      // slots 0..7 valid per mask, slots 8..13 valid
        idle(2, 1'b0);
      end
    end
    // reset in the middle of a word (after k bits), then complete words
    for (k = 0; k < 6; k = k + 1) begin
      for (j = 0; j < 4; j = j + 1) begin
        bits(64'h3F, 6);                                   // all-ones word before
        bits(64'h2A, k);                                   // k bits of a partial word
        if (j == 0) step(1'b0, 1'b1, 1'b1);
        if (j == 1) begin step(1'b0, 1'b1, 1'b0); step(1'b0, 1'b1, 1'b1); end
        if (j == 2) glitch(1'b1, 1'b1);
        if (j == 3) begin step(1'b0, 1'b0, 1'b1); end
        step(1'b1, 1'b0, 1'b0);
        bits(64'h15, 6); bits(64'h00, 6); bits(64'h3F, 6); idle(2, 1'b0);
      end
    end
    // reset at each cycle around the sixth bit / the valid_b pulse
    for (k = 0; k < 4; k = k + 1) begin
      for (j = 0; j < 3; j = j + 1) begin
        step(1'b0, 1'b0, 1'b0); step(1'b1, 1'b0, 1'b0);
        bits(64'h2D, 5 + (k > 0 ? 1 : 0));
        if (k > 1) idle(k - 1, 1'b1);
        if (j == 0) step(1'b0, 1'b1, 1'b1); else if (j == 1) glitch(1'b1, 1'b0); else begin step(1'b0, 1'b0, 1'b0); step(1'b0, 1'b1, 1'b1); end
        bits(64'h0, 3); bits(64'h3F, 6); idle(2, 1'b0);
      end
    end
    // quick reset toggling
    for (k = 0; k < 6; k = k + 1) begin
      step(1'b0, 1'b1, 1'b1); step(1'b1, 1'b1, 1'b0); step(1'b0, 1'b1, 1'b1); step(1'b1, 1'b1, 1'b0);
      bits(64'h1B, 6); glitch(1'b1, 1'b1); bits(64'h24, 7); idle(2, 1'b0);
    end

    // constrained random, different valid densities and data patterns, occasional resets
    for (dens = 0; dens < 4; dens = dens + 1) begin
      for (k = 0; k < 9000; k = k + 1) begin
        rnd = $random(seed);
        if (rnd[9:0] == 10'd0) begin
          step(1'b0, rnd[10], rnd[11]); if (rnd[12]) step(1'b0, rnd[13], rnd[14]);
        end else if (rnd[9:0] == 10'd1) begin
          glitch(rnd[10], rnd[11]);
        end else begin
          case (dens)
            0: step(1'b1, 1'b1, rnd[15]);
            1: step(1'b1, rnd[16] | rnd[17], rnd[15]);
            2: step(1'b1, rnd[16], rnd[15]);
            default: step(1'b1, rnd[16] & rnd[17] & rnd[18], rnd[15]);
          endcase
        end
      end
    end
    for (k = 0; k < 3000; k = k + 1) begin
      rnd = $random(seed);
      step((rnd[6:0] != 7'd0), rnd[8] | rnd[9], rnd[7]);
      if (rnd[6:0] == 7'd0 && rnd[10]) glitch(rnd[11], rnd[12]);
    end
    idle(8, 1'b0);
    @(posedge clk); #20;
    $finish;
  end

  initial begin
    #100_000_000;
    $display("TIMEOUT");
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
