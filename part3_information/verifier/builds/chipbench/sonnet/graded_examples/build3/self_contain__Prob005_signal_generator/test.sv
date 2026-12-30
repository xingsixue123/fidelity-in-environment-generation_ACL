`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg        rst_n;
  reg  [1:0] wave_choice;
  wire [4:0] wave_ref, wave_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

  integer errors  = 0;
  integer samples = 0;

  function automatic bit same(input [4:0] r, input [4:0] d);
    integer i;
    begin
      same = 1'b1;
      for (i = 0; i < 5; i = i + 1)
        if ((r[i] === 1'b0 || r[i] === 1'b1) && r[i] !== d[i]) same = 1'b0;
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same(wave_ref, wave_dut)) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b sel=%0d ref=%0d dut=%0d", $time, rst_n, wave_choice, wave_ref, wave_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  reg [1:0] cur_sel = 2'd0;

  // One clock cycle of stimulus: wait for the edge, drive inputs at +2.
  // Selecting the square wave while wave == 20 is avoided (the prompt's "hold the current value
  // for 10 clocks, then 20" is ambiguous for a current value of 20): the previous selection is
  // simply kept for one more clock in that case.
  task automatic step(input r, input [1:0] s);
    reg [1:0] s2;
    begin
      @(posedge clk); #2;
      s2 = s;
      if (r && s == 2'd0 && cur_sel != 2'd0 && wave_ref === 5'd20) s2 = cur_sel;
      rst_n = r; wave_choice = s2; cur_sel = s2;
    end
  endtask

  // asynchronous reset pulse that does not cover any clock edge (low at +2 .. +6)
  task automatic glitch(input [1:0] s);
    begin
      @(posedge clk); #2;
      wave_choice = s; cur_sel = s; rst_n = 1'b0;
      #4 rst_n = 1'b1;
    end
  endtask

  task automatic run(input [1:0] s, input integer n);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) step(1'b1, s);
    end
  endtask

  reg [31:0] seed = 32'h5EED_0005;
  integer a, b, d, k, j, p, n;
  reg [31:0] rnd;
  reg [1:0] s0, s1;
  integer dwell [0:15];

  initial begin
    dwell[0]=1;  dwell[1]=2;  dwell[2]=3;  dwell[3]=5;  dwell[4]=9;  dwell[5]=10; dwell[6]=11; dwell[7]=15;
    dwell[8]=19; dwell[9]=20; dwell[10]=21; dwell[11]=25; dwell[12]=30; dwell[13]=41; dwell[14]=42; dwell[15]=60;

    rst_n = 1'b0; wave_choice = 2'd0;
    step(1'b0, 2'd0); step(1'b0, 2'd0); step(1'b0, 2'd0);

    // each waveform from reset for several periods
    run(2'd0, 100);
    step(1'b0, 2'd0); run(2'd1, 70);
    step(1'b0, 2'd1); run(2'd2, 100);
    step(1'b0, 2'd2); run(2'd0, 61);
    // selection already non-zero while reset is held, released into each waveform
    for (a = 0; a < 3; a = a + 1) begin
      step(1'b0, a); step(1'b0, a); run(a, 63);
    end
    // every ordered pair of waveforms, switching after many different dwell times
    for (a = 0; a < 3; a = a + 1)
      for (b = 0; b < 3; b = b + 1)
        for (d = 0; d < 16; d = d + 1) begin
          step(1'b0, a);
          run(a, dwell[d]);
          run(b, 45);
        end
    // three-way switching: a -> b -> c with short dwell times in b (counter / direction memory)
    for (a = 0; a < 3; a = a + 1)
      for (b = 0; b < 3; b = b + 1)
        for (d = 0; d < 8; d = d + 1) begin
          step(1'b0, a);
          run(a, 3 + 7 * d);
          run(b, 1 + (d % 4));
          run(a, 45);
          run(b, 1 + (d % 3));
          run(2 - a, 45);
        end
    // reset at every phase of every waveform, released into the same / another waveform
    for (a = 0; a < 3; a = a + 1) begin
      for (p = 0; p < 46; p = p + 1) begin
        run(a, 2 + p);
        step(1'b0, a);
        run(a, 45);
        run(a, 3);
        glitch(a);
        run((a + 1) % 3, 45);
      end
    end
    for (a = 0; a < 3; a = a + 1) begin
      for (p = 0; p < 46; p = p + 3) begin
        run(a, 2 + p);
        step(1'b0, (a + 2) % 3); step(1'b0, a);
        run((a + p) % 3, 25);
        step(1'b0, 2'd1); step(1'b1, 2'd1); step(1'b0, 2'd2); run(a, 30);
      end
    end

    // random walk
    for (k = 0; k < 3000; k = k + 1) begin
      rnd = $random(seed);
      s0 = rnd[1:0] % 3;
      n  = dwell[rnd[7:4]];
      if (rnd[11:8] == 4'd0) begin
        step(1'b0, s0); if (rnd[12]) step(1'b0, rnd[14:13] % 3);
      end else if (rnd[11:8] == 4'd1) begin
        glitch(s0);
      end
      run(s0, 1 + (n % 31));
    end
    // fast switching
    for (k = 0; k < 4000; k = k + 1) begin
      rnd = $random(seed);
      step((rnd[9:0] != 10'd0), rnd[3:2] % 3);
      if (rnd[9:0] == 10'd0 && rnd[10]) glitch(rnd[12:11] % 3);
      if (rnd[15:13] == 3'd0) run(rnd[17:16] % 3, 12);
    end
    run(2'd0, 5);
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
