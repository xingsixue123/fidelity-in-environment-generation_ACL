`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg        rst_n = 1'b1;
  reg        set = 1'b0;
  reg  [3:0] set_num = 4'd0;
  wire       zero_ref, zero_dut;
  wire [3:0] number_ref, number_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(number_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(number_dut));

  reg [31:0] seed = 32'h0BADF00D;
  integer errors = 0;
  integer samples = 0;

  function automatic bit same(input [4:0] r, input [4:0] d);
    integer i;
    begin
      if ((^r) !== 1'bx) same = (r === d);
      else begin
        same = 1'b1;
        for (i = 0; i < 5; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
      end
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same({zero_ref, number_ref}, {zero_dut, number_dut})) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b set=%b set_num=%h ref(z,n)=%b,%h dut=%b,%h", $time, rst_n, set, set_num,
                   zero_ref, number_ref, zero_dut, number_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  // one cycle: wait for the edge, change inputs at +2
  task automatic cyc(input r, input s, input [3:0] n);
    begin
      @(posedge clk); #2;
      rst_n = r; set = s; set_num = n;
    end
  endtask
  task automatic run(input integer n);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) cyc(1, 0, $random(seed));
    end
  endtask
  // asynchronous reset glitch covering no clock edge
  task automatic glitch(input s, input [3:0] n);
    begin
      @(posedge clk); #2;
      set = s; set_num = n;
      rst_n = 1'b0;
      #4;
      rst_n = 1'b1;
    end
  endtask
  // reset asserted at +6 and held for m edges
  task automatic late_reset(input integer m, input s, input [3:0] n);
    integer j;
    begin
      @(posedge clk); #6;
      rst_n = 1'b0; set = s; set_num = n;
      for (j = 0; j < m; j = j + 1) cyc(0, s, n);
      cyc(1, 0, 4'd0);
    end
  endtask
  task automatic reset_n(input integer m, input s, input [3:0] n);
    integer j;
    begin
      for (j = 0; j < m; j = j + 1) cyc(0, s, n);
      cyc(1, 0, 4'd0);
    end
  endtask

  integer k, v, w;
  reg [31:0] r;
  initial begin
    #1 rst_n = 1'b0;
    cyc(0, 0, 0); cyc(0, 1, 4'd9);
    cyc(1, 0, 0);
    run(40);                                 // free running, wraps through F -> 0 twice
    // single-cycle set to every value, followed by free-run
    for (v = 0; v < 16; v = v + 1) begin
      cyc(1, 1, v[3:0]);
      cyc(1, 0, ~v[3:0]);                    // set_num is don't care when set=0
      run(3);
    end
    // set held for several cycles with changing set_num
    for (v = 0; v < 16; v = v + 1) begin
      cyc(1, 1, v[3:0]); cyc(1, 1, 4'd15 - v[3:0]); cyc(1, 1, v[3:0]);
      cyc(1, 0, 4'd5);
      run(2);
    end
    // set exactly when the counter wraps/gets to zero
    cyc(1, 1, 4'hE); cyc(1, 0, 0); cyc(1, 0, 0); cyc(1, 1, 4'h0); cyc(1, 1, 4'h0); cyc(1, 0, 0); run(5);
    cyc(1, 1, 4'hF); cyc(1, 1, 4'hF); run(3);
    cyc(1, 1, 4'h1); cyc(1, 1, 4'h0); run(3);
    // set_num toggling while set=0 must not matter
    for (v = 0; v < 20; v = v + 1) cyc(1, 0, v[3:0] ^ 4'hA);
    // resets
    run(5); reset_n(1, 0, 0); run(6);
    run(3); reset_n(3, 1, 4'h7); run(6);               // set asserted during reset
    cyc(1, 1, 4'h4); reset_n(1, 0, 0); run(4);          // reset right after set
    cyc(1, 1, 4'h0); cyc(1,0,0); reset_n(1, 1, 4'hC); cyc(1, 1, 4'h6); run(4);  // set while reset is released
    glitch(0, 0); run(5);
    run(2); glitch(1, 4'h3); run(5);
    run(3); late_reset(1, 0, 0); run(5);
    run(3); late_reset(2, 1, 4'hB); run(5);
    // reset released with set=1 for the first cycle
    cyc(0, 0, 0); cyc(1, 1, 4'hA); run(5);
    cyc(0, 1, 4'h2); cyc(1, 1, 4'h0); cyc(1, 0, 0); run(5);
    // random phase
    for (k = 0; k < 6000; k = k + 1) begin
      r = $random(seed);
      case (r[7:0])
        8'd0, 8'd1:   cyc(0, r[8], r[15:12]);
        8'd2:         glitch(r[8], r[15:12]);
        8'd3:         late_reset(1 + r[9:8], r[10], r[15:12]);
        8'd4:         begin cyc(0, r[8], r[15:12]); cyc(0, r[9], r[15:12]); end
        default:      cyc(1, (r[19:16] < 4'd5), r[15:12]);
      endcase
      if (rst_n === 1'b0) cyc(1, r[20], r[27:24]);
    end
    // set-heavy random phase
    for (k = 0; k < 1500; k = k + 1) begin
      r = $random(seed);
      cyc((r[7:0] != 8'd9), r[8] | r[9], r[15:12]);
    end
    run(20);
    @(posedge clk); #20;
    $finish;
  end

  initial begin #100_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
