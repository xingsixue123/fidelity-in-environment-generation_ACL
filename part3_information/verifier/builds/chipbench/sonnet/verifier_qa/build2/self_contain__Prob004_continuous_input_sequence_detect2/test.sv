`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg rst_n, data, data_valid;
  wire m_ref, m_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(m_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(m_dut));

  // reference X/Z bits are "don't care", everything else must match exactly
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({255'b0, m_ref}, {255'b0, m_dut})) errors = errors + 1;
      #5;
    end
  end

  // ---------------------------------------------------------------- stimulus helpers
  // "grid point" = 2 ns after a posedge (t = 7, 17, ...). Inputs change on grid points.
  task align;                      // advance to the next grid point (no-op if already on one)
    integer r;
    begin
      r = ($time + 3) % 10;
      if (r != 0) #(10 - r);
    end
  endtask

  task cyc(input d, input v);      // one clock with the given data / data_valid
    begin data = d; data_valid = v; @(posedge clk); #2; end
  endtask

  task vbit(input b);              // valid bit
    begin cyc(b, 1'b1); end
  endtask

  task ibit;                       // invalid cycle with random data
    begin cyc($urandom, 1'b0); end
  endtask

  // send n valid bits of v (v[n-1] first); before each bit, with probability pinv/100,
  // 1..3 invalid cycles (random data) are inserted
  task vbits(input [31:0] v, input integer n, input integer pinv);
    integer i, j, c;
    begin
      for (i = n - 1; i >= 0; i = i - 1) begin
        if (($urandom % 100) < pinv) begin
          c = 1 + $urandom % 3;
          for (j = 0; j < c; j = j + 1) ibit;
        end
        vbit(v[i]);
      end
    end
  endtask

  // asynchronous reset event starting at a grid point: off = 0 (posedge+2) or 5 (posedge+7);
  // dur = 5,10,15,.. ns (dur=5,off=0 is a glitch that contains no rising clock edge)
  task rstev(input integer off, input integer dur);
    begin
      if (off != 0) #(off);
      rst_n = 0; #(dur); rst_n = 1;
      align;
    end
  endtask

  task rstev_rand;
    begin rstev(5 * ($urandom % 2), 5 * (1 + $urandom % 4)); end
  endtask

  task rsthold(input integer nn);   // reset held over nn rising edges, random inputs meanwhile
    integer i;
    begin
      rst_n = 0;
      for (i = 0; i < nn; i = i + 1) cyc($urandom, $urandom);
      rst_n = 1;
    end
  endtask

  // ---------------------------------------------------------------- stimulus
  localparam [3:0] P = 4'b0110;
  integer n, k, op, pi, dens;

  task rnd_cycles(input integer cnt, input integer pvalid);   // fully random data, data_valid with pvalid %
    integer i;
    begin
      for (i = 0; i < cnt; i = i + 1) cyc($urandom, ($urandom % 100) < pvalid);
    end
  endtask

  task unit;
    begin
      op = $urandom % 22;
      pi = ($urandom % 3 == 0) ? 0 : (($urandom % 2) ? 30 : 60);       // invalid-cycle insertion probability
      case (op)
        0, 1, 2:  rnd_cycles(1 + $urandom % 12, 20 + $urandom % 81);
        3, 4:     vbits(P, 4, pi);                                         // plain sequence (maybe with gaps)
        5:        begin vbits(P, 4, pi); vbits(P, 4, pi); end              // 0110 then 0110 directly
        6:        begin vbits(P, 4, 0); vbits(6'b110110, 6, pi); end       // 0110 110 : shared 0 not reused
        7:        begin vbits(P, 4, 0); vbit(0); vbits(3'b110, 3, 0); end  // 0110 0110
        8:        begin vbits(P, 4, 0); ibit; vbits(P, 4, 0); end          // invalid in the match cycle
        9:        begin vbits(P, 4, 0); ibit; vbits(3'b110, 3, 0); end     // ... so the 0 before is not reused
        10:       begin vbits(P, 4, 0); ibit; ibit; vbit(0); vbits(3'b110, 3, 0); end
        11:       begin vbits(P, 4, 0); vbit(1); vbits(P, 4, 0); end       // valid 1 in the match cycle
        12:       begin vbits(4'b0111, 4, pi); vbits(P, 4, pi); end        // near misses
        13:       begin vbits(4'b0100, 4, pi); vbits(P, 4, pi); end
        14:       begin vbits(5'b00110, 5, pi); end                        // 0 0110 : restart with a new 0
        15:       begin vbits(6'b010110, 6, pi); end                       // 01 0110
        16:       begin vbits(7'b0110110, 7, pi); end
        17:       begin vbits(P, 4, 0); rstev_rand; end                    // reset while match is high
        18:       begin vbits(3'b011, 3, pi); rstev_rand; vbit(0); vbits(3'b110, 3, 0); end  // reset in the middle
        19:       begin k = 1 + $urandom % 3; vbits(P >> (4 - k), k, 0); ibit; rstev_rand; vbits(P, 4 - k, 0); end
        20:       rsthold(1 + $urandom % 3);
        21:       begin vbits(P, 4, 0); rstev(0, 5); vbits(P, 4, 0); end   // glitch on the match cycle
      endcase
    end
  endtask

  initial begin
    rst_n <= 0; data <= 0; data_valid <= 0;
    @(posedge clk); @(posedge clk); #2;       // reset low over the first two edges (also from t = 0)
    rst_n = 1;
    // directed part
    vbits(P, 4, 0); ibit; ibit;
    vbits(P, 4, 0); vbit(0); vbits(3'b110, 3, 0); ibit;
    vbits(P, 4, 0); vbit(1); vbit(1); vbit(0); ibit;
    vbits(5'b00110, 5, 0); ibit;
    vbits(6'b010110, 6, 0); ibit;
    for (k = 0; k < 32; k = k + 1) begin vbits(k[4:0], 5, 0); ibit; ibit; end
    // every 8-bit valid stream once, followed by a 0110-free tail
    for (k = 0; k < 256; k = k + 1) begin vbits(k[7:0], 8, 25); vbit(1); vbit(1); end
    // random part: phases with different data_valid densities
    for (dens = 100; dens >= 10; dens = dens - 30) rnd_cycles(1500, dens);
    for (n = 0; n < 5000; n = n + 1) begin
      unit;
      if (($urandom % 30) == 0) rstev_rand;
    end
    rnd_cycles(3000, 70);
    ibit; ibit;
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
