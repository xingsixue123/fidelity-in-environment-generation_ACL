`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst_n;
  reg  [1:0] wave_choice;
  wire [4:0] wave_ref, wave_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

  integer errors = 0, samples = 0;
  integer n_sq = 0, n_saw = 0, n_tri = 0;
  reg chk_en = 0;
  function automatic bit mism(input [4:0] r, input [4:0] d);
    integer i;
    begin
      mism = 0;
      for (i = 0; i < 5; i = i + 1)
        if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
    end
  endfunction
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism(wave_ref, wave_dut)) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b choice=%0d wave ref=%0d dut=%0d", $time, rst_n, wave_choice, wave_ref, wave_dut);
      end
    end
  endtask
  // 4 sample points per cycle: posedge+1, +3, negedge+1 (+6), +9 (reset is ASYNCHRONOUS per the prompt: reset events are also sampled right after they happen)
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end
  always @(posedge clk) if (chk_en && rst_n) case (wave_choice) 0: n_sq++; 1: n_saw++; default: n_tri++; endcase

  // ---------------- stimulus ----------------
  // The prompt does not define what happens when the square wave is selected while wave is already 20
  // (hold 20 then go to 0, or 20 for 20 clocks?).  That single corner is never stimulated: when the stimulus would newly select
  // square while the reference wave is 20, the previous selection is kept for one more clock instead.
  reg [1:0] cur = 0;       // wave_choice applied at the previous clock edge
  task automatic setsel(input [1:0] want, input r_n);   // called at posedge+2
    reg [1:0] ch;
    begin
      ch = want;
      if (r_n && ch == 2'd0 && cur != 2'd0 && wave_ref === 5'd20) ch = cur;
      wave_choice = ch; cur = ch;
    end
  endtask
  task automatic stepx(input r_n, input [1:0] want, input late);   // rst_n changes at +2 or (late) at +7
    begin
      @(posedge clk); #2;
      setsel(want, r_n);
      if (late && r_n !== rst_n) begin #5 rst_n = r_n; #1 compare; end
      else rst_n = r_n;
    end
  endtask
  task automatic glitch(input [1:0] want);                         // reset pulse entirely between two clock edges (rst_n was 1)
    begin
      @(posedge clk); #2;
      setsel(want, 1'b1);
      rst_n = 0; #1 compare; #4 rst_n = 1; #1 compare;
    end
  endtask
  task automatic run(input [1:0] ch, input integer n);
    repeat (n) stepx(1, ch, 0);
  endtask
  task automatic rstc(input integer n, input [1:0] ch);
    repeat (n) stepx(0, ch, 0);
  endtask
  task automatic rstmode(input integer mode, input integer n, input [1:0] ch);   // 0: at +2, 1: at +7, 2: glitch
    begin
      case (mode)
        0: rstc(n, ch);
        1: begin stepx(0, ch, 1); rstc(n - 1, ch); end
        default: glitch(ch);
      endcase
    end
  endtask
  function automatic integer pick_dwell(input integer r);
    case (r % 8)
      0: pick_dwell = 1;
      1: pick_dwell = 1 + ($urandom % 3);
      2: pick_dwell = 3 + ($urandom % 8);
      3: pick_dwell = 8 + ($urandom % 6);
      4: pick_dwell = 9 + ($urandom % 14);
      5: pick_dwell = 19 + ($urandom % 24);
      6: pick_dwell = 20 + ($urandom % 41);
      default: pick_dwell = 1 + ($urandom % 25);
    endcase
  endfunction

  integer ii, jj, kk, ff, tt, dd;
  reg [1:0] c3;
  initial begin
    rst_n = 0; wave_choice = 0;
    rstc(3, 0);
    chk_en = 1;
    // ---- each waveform from reset ----
    run(0, 130);
    rstc(2, 1); run(1, 110);
    rstc(1, 2); run(2, 140);
    rstc(2, 0); run(0, 45);
    // ---- reset released with the other waveforms already selected, selection changed during reset ----
    for (ii = 0; ii < 3; ii = ii + 1) begin
      rstc(2, ii); run(ii, 55);
      rstc(2, ii); run((ii + 1) % 3, 55);
      rstc(1, (ii + 2) % 3); rstc(2, ii); run(ii, 50);
    end
    // ---- switching: every ordered pair, every dwell time (so every entry value of wave, up and down phases) ----
    for (ff = 0; ff < 3; ff = ff + 1)
      for (tt = 0; tt < 3; tt = tt + 1)
        if (ff != tt)
          for (dd = 1; dd <= 46; dd = dd + 1) begin
            rstc(1 + (dd % 2), ff); run(ff, dd); run(tt, 52); run(ff, 22);
          end
    // ---- re-selecting square after a short visit elsewhere (the 10-clock hold must restart) ----
    for (dd = 1; dd <= 24; dd = dd + 1)
      for (jj = 1; jj <= 3; jj = jj + 1) begin
        rstc(1, 0); run(0, dd); run(1 + (jj % 2), jj); run(0, 45); run(2, 3); run(0, 25);
      end
    // ---- selection changing every clock / every few clocks ----
    for (kk = 0; kk < 4000; kk = kk + 1) begin c3 = $urandom % 3; stepx(1, c3, 0); end
    for (kk = 0; kk < 600; kk = kk + 1) begin c3 = $urandom % 3; run(c3, 1 + $urandom % 4); end
    // ---- reset at every phase of every waveform: all timings ----
    for (ii = 0; ii < 3; ii = ii + 1)
      for (dd = 1; dd <= 44; dd = dd + 1)
        for (jj = 0; jj < 3; jj = jj + 1) begin
          rstc(1, ii); run(ii, dd); rstmode(jj, 1 + (dd % 3), (dd % 5 == 0) ? (ii + 1) % 3 : ii); run((dd % 7 == 0) ? (ii + 2) % 3 : ii, 28);
        end
    // ---- constrained random ----
    for (kk = 0; kk < 1500; kk = kk + 1) begin
      run($urandom % 3, pick_dwell($urandom));
      if (($urandom % 100) < 12) rstmode($urandom % 3, 1 + ($urandom % 4), $urandom % 3);
    end
    run(0, 25);
    @(posedge clk); #9;
    $finish;
  end

  final begin
    $display("info: cycles with square/saw/tri selected = %0d / %0d / %0d", n_sq, n_saw, n_tri);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin #100_000_000; $display("TIMEOUT"); $finish; end
endmodule
