`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n, read_en, write_en;
  reg [7:0] read_addr, write_addr;
  reg [3:0] write_data;
  wire [3:0] r_rd, d_rd;

  RefModule rm  (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                 .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(r_rd));
  TopModule dut (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                 .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(d_rd));

  integer errors = 0, samples = 0;
  reg chk_en = 1'b0;

  task automatic check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (r_rd !== d_rd) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ref=%h dut=%h (re=%b ra=%0d we=%b wa=%0d wd=%h rst_n=%b)", $time, r_rd, d_rd, read_en, read_addr, write_en, write_addr, write_data, rst_n);
        end
      end
    end
  endtask

  always @(posedge clk) begin #4.5 check(); #5 check(); end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #20000000; $display("TIMEOUT"); $finish; end

  // ---------------------------------------------------------------------------
  // Memory knowledge model used ONLY to keep the stimulus inside the specified behaviour:
  //   0 = known zero (never written since power-up), 1 = known written value,
  //   2 = unknown (written before a reset: the prompt does not say whether reset clears the array)
  // Reads (read_en=1) are only issued to addresses whose state is not 2. Address bits [7:3] are always 0.
  // ---------------------------------------------------------------------------
  integer st [0:7];
  integer ii;
  initial for (ii = 0; ii < 8; ii = ii + 1) st[ii] = 0;

  function automatic integer find_readable(input integer start);
    integer i, a;
    begin
      find_readable = -1;
      for (i = 0; i < 8; i = i + 1) begin
        a = (start + i) % 8;
        if (st[a] != 2 && find_readable < 0) find_readable = a;
      end
    end
  endfunction

  task automatic fix_read;
    integer a;
    begin
      if (read_en && st[read_addr[2:0]] == 2) begin
        a = find_readable(read_addr[2:0]);
        if (a < 0) read_en = 1'b0;
        else       read_addr = a;
      end
    end
  endtask

  // ---- helpers: everything starts/ends at posedge+1 ----
  task automatic run(input integer n);
    begin repeat (n) @(posedge clk); #1; end
  endtask

  task automatic step;           // inputs are set: model the write, pass one edge
    begin
      if (write_en) st[write_addr[2:0]] = 1;
      run(1);
    end
  endtask

  task automatic drv(input re, input [2:0] ra, input we, input [2:0] wa, input [3:0] wd);
    begin
      read_en = re; read_addr = {5'b0, ra}; write_en = we; write_addr = {5'b0, wa}; write_data = wd;
      fix_read();
      step();
    end
  endtask

  task automatic idle(input integer n);   // no read, no write; address/data pins keep wiggling
    integer i;
    begin
      for (i = 0; i < n; i = i + 1)
        drv(1'b0, $urandom_range(0, 7), 1'b0, $urandom_range(0, 7), $urandom_range(0, 15));
    end
  endtask

  task automatic rand_inputs(input integer pr, input integer pw, input integer pcol);
    begin
      read_en    = ($urandom_range(0, 15) < pr);
      write_en   = ($urandom_range(0, 15) < pw);
      read_addr  = $urandom_range(0, 7);
      write_addr = $urandom_range(0, 7);
      write_data = $urandom_range(0, 15);
      if ($urandom_range(0, 15) < pcol) read_addr = write_addr;
      fix_read();
    end
  endtask

  task automatic gen(input integer n, input integer pr, input integer pw, input integer pcol);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) begin
        rand_inputs(pr, pw, pcol);
        step();
      end
    end
  endtask

  // Asynchronous reset: assert at posedge+a, stay low for 'hold' clock edges (0 = glitch with no clock edge
  // inside), release 'rel' ns after the last held edge, then pass one clock edge with reset high.
  // The inputs present at the call are held through all these edges (the caller sets them first).
  task automatic do_reset(input integer a, input integer hold, input integer rel);
    integer i;
    begin
      for (i = 0; i < 8; i = i + 1) if (st[i] == 1) st[i] = 2;
      // a write attempted on an edge while rst_n is low is not specified either (reset vs. write): that address is unknown
      if (write_en && hold != 0) st[write_addr[2:0]] = 2;
      fix_read();
      #(a-1) rst_n = 1'b0;
      if (hold == 0) begin
        #((a + rel > 9) ? (9 - a) : rel) rst_n = 1'b1;   // glitch: no clock edge inside the low pulse
      end else begin
        repeat (hold) @(posedge clk);
        #(rel) rst_n = 1'b1;
      end
      @(posedge clk); #1;
      if (write_en) st[write_addr[2:0]] = 1;     // the edge after release is a normal edge
    end
  endtask

  task automatic rnd_reset;
    integer hold;
    begin
      rand_inputs($urandom_range(0, 16), $urandom_range(0, 16), $urandom_range(0, 8));
      hold = $urandom_range(0, 3);
      if ($urandom_range(0, 7) == 0) hold = $urandom_range(4, 6);
      do_reset($urandom_range(2, 8), hold, (hold == 0) ? 1 : $urandom_range(1, 8));
    end
  endtask

  integer k, j, a, b, d;
  initial begin
    rst_n = 1'b1; read_en = 1'b0; write_en = 1'b0;
    read_addr = 8'd0; write_addr = 8'd0; write_data = 4'd0;
    #2 rst_n = 1'b0;
    chk_en = 1'b1;
    #35;
    rst_n = 1'b1;
    @(posedge clk); #1;

    // ---- power-up contents are 0: read every address, back-to-back and with idle gaps
    for (a = 0; a < 8; a = a + 1) drv(1'b1, a, 1'b0, 0, 4'hF);
    idle(3);
    for (a = 7; a >= 0; a = a - 1) begin drv(1'b1, a, 1'b0, 0, 4'hF); idle(1); end
    // ---- write all addresses with distinct values (also 0 and F), no reads
    for (a = 0; a < 8; a = a + 1) drv(1'b0, 0, 1'b1, a, (a == 0) ? 4'hF : (a == 7) ? 4'h0 : (a * 3 + 1));
    // ---- read all back, pipelined (read address changes every cycle, 1-cycle latency visible)
    for (a = 0; a < 8; a = a + 1) drv(1'b1, a, 1'b0, 0, 4'h5);
    for (a = 7; a >= 0; a = a - 1) drv(1'b1, a, 1'b0, 0, 4'hA);
    for (a = 0; a < 8; a = a + 1) drv(1'b1, (a * 5) % 8, 1'b0, 0, 4'h3);
    // ---- read_en low holds read_data while addresses change and writes happen
    drv(1'b1, 3'd2, 1'b0, 0, 0);
    for (k = 0; k < 10; k = k + 1) drv(1'b0, k % 8, 1'b1, (k + 1) % 8, k + 4);
    drv(1'b1, 3'd2, 1'b0, 0, 0);
    idle(4);
    // ---- write_en low does not write
    for (a = 0; a < 8; a = a + 1) drv(1'b0, 0, 1'b0, a, ~a);
    for (a = 0; a < 8; a = a + 1) drv(1'b1, a, 1'b0, 0, 4'h0);
    // ---- simultaneous read and write, different addresses
    for (a = 0; a < 8; a = a + 1) drv(1'b1, a, 1'b1, (a + 3) % 8, a ^ 4'h9);
    for (a = 0; a < 8; a = a + 1) drv(1'b1, a, 1'b0, 0, 4'h0);
    // ---- simultaneous read and write to the SAME address: read returns old content, new content next edge
    for (a = 0; a < 8; a = a + 1) begin
      drv(1'b1, a, 1'b1, a, ~a);       // read old
      drv(1'b1, a, 1'b0, 0, 4'h0);     // read new
      drv(1'b1, a, 1'b1, a, a + 2);    // read previous, write another value
      drv(1'b1, a, 1'b1, a, 4'h6);     // back-to-back
      drv(1'b0, a, 1'b0, 0, 4'h0);
      drv(1'b1, a, 1'b0, 0, 4'h0);
    end
    // read_en held high over a write to the read address
    drv(1'b1, 3'd4, 1'b0, 0, 4'h0);
    drv(1'b1, 3'd4, 1'b1, 4, 4'h1);
    drv(1'b1, 3'd4, 1'b1, 4, 4'h2);
    drv(1'b1, 3'd4, 1'b1, 4, 4'h4);
    drv(1'b1, 3'd4, 1'b0, 4, 4'h8);
    // write then read the next cycle / two cycles later
    for (a = 0; a < 8; a = a + 1) begin
      drv(1'b0, 0, 1'b1, a, 4'hC ^ a); drv(1'b1, a, 1'b0, 0, 4'h0);
      drv(1'b0, 0, 1'b1, a, 4'h3 ^ a); drv(1'b0, 0, 1'b0, 0, 4'h0); drv(1'b1, a, 1'b0, 0, 4'h0);
    end

    // ---- reset behaviour (stored array contents after reset are not stimulated until re-written)
    // read_data non-zero, asynchronous reset at different points of the cycle, then it must be 0 and hold 0
    for (k = 0; k < 24; k = k + 1) begin
      drv(1'b0, 0, 1'b1, k % 8, 4'h8 | k);
      drv(1'b1, k % 8, 1'b0, 0, 0);
      drv(1'b0, 0, 1'b0, 0, 0);
      // inputs for the edges inside reset: read enabled (must not leak into read_data), write enabled
      read_en = k[0]; write_en = k[1]; read_addr = (k + 1) % 8; write_addr = (k + 2) % 8; write_data = k;
      do_reset(2 + (k % 7), (k % 4), (k % 4 == 0) ? 1 + (k % 3) : 1 + (k % 8));
      idle(3 + (k % 3));              // hold 0 with read_en low
      // after reset: re-write all addresses and read them
      for (a = 0; a < 8; a = a + 1) drv(1'b0, 0, 1'b1, a, a * 2 + k);
      for (a = 0; a < 8; a = a + 1) drv(1'b1, a, 1'b0, 0, 0);
    end
    // reset while read_en is held high through the whole reset and the edge after
    for (k = 0; k < 12; k = k + 1) begin
      drv(1'b0, 0, 1'b1, 1, 4'hD);
      drv(1'b1, 3'd1, 1'b0, 0, 0);
      read_en = 1'b1; read_addr = 8'd1; write_en = 1'b0; write_addr = 8'd1; write_data = 4'h2;
      do_reset(2 + (k % 7), 1 + (k % 3), 1 + (k % 7));
      drv(1'b0, 0, 1'b1, 1, 4'hE);
      drv(1'b1, 3'd1, 1'b0, 0, 0);
    end

    // ---- constrained random: several enable densities, collision probabilities
    gen(300, 16, 16, 0);
    gen(300, 16, 16, 8);
    gen(300, 16, 16, 16);
    gen(300, 8, 8, 4);
    gen(300, 8, 8, 12);
    gen(300, 2, 2, 8);
    gen(300, 16, 2, 4);
    gen(300, 2, 16, 4);
    gen(300, 1, 1, 8);
    gen(300, 12, 6, 6);
    gen(300, 6, 12, 6);
    // ---- random with random resets in between
    for (j = 0; j < 250; j = j + 1) begin
      gen($urandom_range(1, 40), $urandom_range(0, 16), $urandom_range(0, 16), $urandom_range(0, 12));
      rnd_reset();
      gen($urandom_range(0, 12), $urandom_range(0, 16), $urandom_range(0, 16), $urandom_range(0, 12));
    end
    gen(400, 10, 10, 6);
    idle(5);
    $finish;
  end
endmodule
