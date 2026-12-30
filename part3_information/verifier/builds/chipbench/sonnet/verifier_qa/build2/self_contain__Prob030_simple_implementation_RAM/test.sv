`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg        rst_n, read_en, write_en;
  reg  [7:0] read_addr, write_addr;
  reg  [3:0] write_data;
  wire [3:0] q_ref, q_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                   .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(q_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                   .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(q_dut));

  // reference X (and only reference X) is "don't care" per bit (wildcard equality, vectorised)
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({252'b0, q_ref}, {252'b0, q_dut})) errors = errors + 1;
      #5;
    end
  end

  // ---------------------------------------------------------------------------
  // stimulus.  valid[i] = location i holds defined contents (0 after start-up; after a mid-run
  // reset it is cleared and only set again by a write): reads only go to valid locations,
  // addresses are always 0..7, nothing is written while rst_n is low.
  // ---------------------------------------------------------------------------
  reg [7:0] valid;
  integer n, m, k, a, kind, nc, cnt_pick;

  // one clock slot: inputs applied 2 ns after the posedge
  task cyc(input re, input we, input [2:0] ra, input [2:0] wa, input [3:0] wd);
    begin
      @(posedge clk); #2;
      read_en = re; write_en = we;
      read_addr = {5'b0, ra}; write_addr = {5'b0, wa}; write_data = wd;
      if (re && !valid[ra]) $display("TB ERROR: read of undefined location %0d", ra);
      if (we) valid[wa] = 1'b1;
    end
  endtask

  // mid-run asynchronous reset event, called on the 2 ns-after-posedge grid.
  //   kind 0: glitch  : low from +3 to +8 (no clock edge inside)
  //   kind 1: spans nc posedges, released 2 ns after the last one
  //   kind 2: spans nc posedges, released 7 ns after the last one
  // write_en is low for the whole reset (no write during reset); read_en may be high while an edge is in reset.
  task rst_event(input integer kd, input integer ncy, input re_during);
    integer j;
    begin
      #1;
      rst_n = 1'b0; write_en = 1'b0; valid = 8'h00;
      read_en = (kd == 0) ? 1'b0 : re_during;
      read_addr = {5'b0, 3'($urandom)};
      write_addr = {5'b0, 3'($urandom)}; write_data = $urandom;
      if (kd == 0) begin
        #5; rst_n = 1'b1; read_en = 1'b0;
        @(posedge clk); #2;
      end else if (kd == 1) begin
        for (j = 0; j < ncy; j = j + 1) begin @(posedge clk); #2; end
        rst_n = 1'b1; read_en = 1'b0;
        // the edge after release is an idle one (read_en = write_en = 0)
        @(posedge clk); #2;
      end else begin
        for (j = 0; j < ncy; j = j + 1) begin @(posedge clk); end
        #7; rst_n = 1'b1; read_en = 1'b0;
        @(posedge clk); #2;
      end
    end
  endtask

  // random valid location, or 0 if none
  function [2:0] pick_valid(input [7:0] v);
    integer t, c;
    reg [2:0] r;
    begin
      r = 3'd0; c = 0;
      for (t = 0; t < 8; t = t + 1)
        if (v[t]) begin
          c = c + 1;
          if (($urandom % c) == 0) r = t;
        end
      pick_valid = r;
    end
  endfunction

  // one random cycle
  task rnd_cyc(input integer p_re, input integer p_we, input integer p_same);
    reg re, we; reg [2:0] ra, wa; reg [3:0] wd;
    begin
      re = (($urandom % 100) < p_re);
      we = (($urandom % 100) < p_we);
      wa = $urandom; wd = $urandom;
      ra = pick_valid(valid);
      if (we && valid[wa] && (($urandom % 100) < p_same)) ra = wa;   // same-address read/write
      if (valid == 8'h00) re = 1'b0;
      if (!re && ($urandom % 2)) ra = $urandom;                      // address garbage while read_en = 0
      cyc(re, we, ra, wa, wd);
    end
  endtask

  initial begin
    // all inputs: initial values at time 0 (nonblocking); reset asserted from t = 0
    rst_n <= 1'b0; read_en <= 1'b0; write_en <= 1'b0;
    read_addr <= 8'd0; write_addr <= 8'd0; write_data <= 4'd0;
    valid = 8'hFF;                                  // start-up contents are 0 everywhere
    @(posedge clk); #2;                             // t = 7
    read_en = 1'b1; read_addr = 8'd5;               // read_en high while in reset: read_data must stay 0
    @(posedge clk); #2;                             // t = 17: release
    rst_n = 1'b1;

    // 1. start-up: every never-written location reads 0
    for (n = 0; n < 8; n = n + 1) cyc(1, 0, n[2:0], 3'd0, 4'd0);
    for (n = 7; n >= 0; n = n - 1) cyc(1, 0, n[2:0], 3'd0, 4'hF);
    cyc(0, 0, 3'd2, 3'd0, 4'd0);
    cyc(1, 0, 3'd6, 3'd1, 4'd9);
    // first write to a never-written location with simultaneous read of it (old = 0)
    cyc(1, 1, 3'd4, 3'd4, 4'hB);
    cyc(1, 0, 3'd4, 3'd0, 4'd0);
    cyc(0, 0, 3'd4, 3'd0, 4'd0);

    // 2. fill every location with a distinct nonzero value (read_en low: read_data holds), then read back
    for (n = 0; n < 8; n = n + 1) cyc(0, 1, n[2:0], n[2:0], (n * 3 + 5) & 15);
    for (n = 0; n < 8; n = n + 1) cyc(1, 0, n[2:0], 3'd0, 4'd0);
    for (n = 7; n >= 0; n = n - 1) cyc(1, 0, n[2:0], 3'd7 - n[2:0], 4'd0);

    // 3. read_data holds while read_en is low (address and writes keep changing)
    cyc(1, 0, 3'd3, 3'd0, 4'd0);
    for (n = 0; n < 10; n = n + 1) cyc(0, n[0], n[2:0] + 3'd1, n[2:0], 4'd2 + n[3:0]);
    cyc(1, 0, 3'd3, 3'd0, 4'd0);
    cyc(0, 0, 3'd5, 3'd0, 4'd0);
    cyc(0, 1, 3'd5, 3'd5, 4'd1);

    // 4. simultaneous read + write of the same address: old contents, new contents afterwards
    for (n = 0; n < 8; n = n + 1) begin
      cyc(1, 1, n[2:0], n[2:0], (n * 5 + 7) & 15);
      cyc(1, 0, n[2:0], 3'd0, 4'd0);
    end
    for (n = 0; n < 8; n = n + 1) cyc(1, 1, n[2:0], n[2:0], ~((n * 5 + 7) & 15));  // back-to-back
    cyc(1, 0, 3'd7, 3'd0, 4'd0);
    cyc(1, 1, 3'd2, 3'd2, 4'd0);                    // write 0, read old
    cyc(1, 1, 3'd2, 3'd2, 4'd15);                   // read 0, write 15
    cyc(1, 1, 3'd2, 3'd2, 4'd6);                    // read 15
    cyc(1, 0, 3'd2, 3'd2, 4'd0);                    // read 6
    // read and write of different addresses in the same cycle
    cyc(1, 1, 3'd1, 3'd6, 4'd3);
    cyc(1, 1, 3'd6, 3'd1, 4'd12);
    cyc(1, 0, 3'd1, 3'd0, 4'd0);
    cyc(1, 0, 3'd6, 3'd0, 4'd0);
    // write while read_en low, then read next cycle; consecutive writes to one location
    cyc(0, 1, 3'd0, 3'd0, 4'd10);
    cyc(0, 1, 3'd0, 3'd0, 4'd5);
    cyc(1, 0, 3'd0, 3'd0, 4'd0);
    cyc(1, 1, 3'd0, 3'd0, 4'd8);
    cyc(1, 1, 3'd0, 3'd0, 4'd9);
    cyc(1, 0, 3'd0, 3'd0, 4'd0);

    // 5. directed mid-run resets: read_data must clear before the next edge, hold 0 afterwards;
    //    then every location is rewritten before any read
    for (kind = 0; kind < 3; kind = kind + 1) begin
      for (nc = 1; nc <= ((kind == 0) ? 1 : 3); nc = nc + 1) begin
        cyc(1, 0, 3'd1, 3'd0, 4'd0);                // read_data now non-zero (value of location 1)
        if (nc == 2) cyc(1, 1, 3'd1, 3'd1, 4'd13);
        rst_event(kind, nc, (nc != 2));             // reset (read_en high while an edge is in reset when re_during)
        cyc(0, 0, 3'd3, 3'd0, 4'd0);                // read_en low: read_data stays 0
        cyc(0, 0, 3'd3, 3'd0, 4'd0);
        for (n = 0; n < 8; n = n + 1) cyc(0, 1, 3'(n + kind + nc), 3'(n + kind + nc), 4'(n * 7 + kind + nc + 1));
        for (n = 0; n < 8; n = n + 1) cyc(1, 0, 3'(n * 3), 3'd0, 4'd0);
        cyc(1, 1, 3'd5, 3'd5, 4'd14);
        cyc(1, 0, 3'd5, 3'd0, 4'd0);
      end
    end
    // reset while a write is pending / reset right after a read-write pair, then immediate write + read
    cyc(1, 1, 3'd4, 3'd4, 4'd7);
    rst_event(1, 1, 1'b1);
    cyc(0, 1, 3'd0, 3'd0, 4'd1);
    cyc(1, 1, 3'd0, 3'd0, 4'd2);                    // read_en high right after reset, location just written
    cyc(1, 0, 3'd0, 3'd0, 4'd0);
    for (n = 1; n < 8; n = n + 1) cyc(0, 1, n[2:0], n[2:0], 4'd15 - n[3:0]);
    for (n = 0; n < 8; n = n + 1) cyc(1, 0, n[2:0], 3'd0, 4'd0);

    // 6. random traffic, several enable densities, same-address read/write, random mid-run resets
    for (m = 0; m < 12; m = m + 1) begin
      for (n = 0; n < 250; n = n + 1) begin
        case (m % 6)
          0: rnd_cyc(50, 50, 25);
          1: rnd_cyc(80, 30, 40);
          2: rnd_cyc(30, 80, 30);
          3: rnd_cyc(95, 95, 60);
          4: rnd_cyc(15, 15, 20);
          default: rnd_cyc(60, 60, 50);
        endcase
        if (($urandom % 60) == 0) begin
          kind = $urandom % 3;
          rst_event(kind, 1 + ($urandom % 3), $urandom);
        end
      end
    end
    // finish with a clean read-out
    for (n = 0; n < 8; n = n + 1) if (valid[n]) cyc(1, 0, n[2:0], 3'd0, 4'd0);
    @(posedge clk); #2;
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
