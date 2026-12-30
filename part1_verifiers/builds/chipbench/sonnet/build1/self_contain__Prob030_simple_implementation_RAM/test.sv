`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg read_en = 1'b0;
  reg write_en = 1'b0;
  reg [7:0] read_addr = 8'd0;
  reg [7:0] write_addr = 8'd0;
  reg [3:0] write_data = 4'd0;
  wire [3:0] read_data_r, read_data_d;

  task fill;
    integer j;
    begin
      write_en = 1; read_en = 0;
      for (j = 0; j < 8; j = j + 1) begin write_addr = (j * 3) % 8; write_data = $urandom; cyc; end
      write_en = 0;
    end
  endtask
  task rand_phase(input integer n, input integer pw, input integer pr);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) begin
        write_en = (($urandom % 100) < pw); read_en = (($urandom % 100) < pr);
        write_addr = $urandom % 8; read_addr = $urandom % 8; write_data = $urandom;
        if ($urandom % 4 == 0) read_addr = write_addr;       // same-address read during write
        cyc;
      end
    end
  endtask

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_d));
  wire [3:0] rv = {read_data_r};
  wire [3:0] dv = {read_data_d};
  wire [3:0] cmask = {4{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [3:0] rm, dm;
  task do_check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        rm = rv | ~cmask; dm = dv | ~cmask;
        if (rm !== (rm ^ dm ^ rm)) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h mask=%h", $time, rv, dv, cmask);
        end
      end
    end
  endtask
  always @(posedge clk) begin
    #1 do_check;
    #2 do_check;
    #3 do_check;
    #3 do_check;
  end
  function integer best_err(input integer dummy);
    integer b, q;
    begin
      b = errors;
      for (q = 0; q < 0; q = q + 1) if (erra[q] < b) b = erra[q];
      best_err = b;
    end
  endfunction
  task cyc; begin @(posedge clk); #2; end endtask
  task ncyc(input integer n); begin repeat (n) cyc; end endtask
  initial begin

    integer k, j;
    ncyc(3); rst_n = 1; ncyc(1);
    // all locations are initialised to zero: read every address (with read_en low in between: read_data holds)
    for (j = 0; j < 8; j = j + 1) begin read_en = 1; read_addr = j; cyc; read_en = 0; cyc; end
    // write then read back
    write_en = 1; write_addr = 3; write_data = 4'hA; cyc; write_en = 0;
    read_en = 1; read_addr = 3; cyc; read_en = 0; ncyc(2);
    // read during a write to the same address: old data is returned
    write_en = 1; write_addr = 3; write_data = 4'h5; read_en = 1; read_addr = 3; cyc; write_en = 0; cyc; read_en = 0; ncyc(2);
    // read_en low: read_data holds although the address changes / data written
    write_en = 1; write_addr = 6; write_data = 4'h9; cyc; write_en = 0; read_addr = 6; ncyc(3); read_en = 1; cyc; read_en = 0; ncyc(2);
    for (k = 0; k < 40; k = k + 1) begin
      rand_phase(60 + $urandom % 80, 20 + $urandom % 70, 20 + $urandom % 80);
      case ($urandom % 4)
        0: begin rst_n = 0; cyc; rst_n = 1; end
        1: begin rst_n = 0; #2; rst_n = 1; #1; end
        2: begin rst_n = 0; ncyc(2 + $urandom % 2); rst_n = 1; end
        default: begin write_en = 0; read_en = 0; cyc; end
      endcase
      // the contents after a reset are not specified beyond "initialised to 0": rewrite every location before reading again
      fill;
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
