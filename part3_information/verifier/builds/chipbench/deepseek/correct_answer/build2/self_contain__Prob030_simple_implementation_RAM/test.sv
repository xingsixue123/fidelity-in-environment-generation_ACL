`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  reg read_en;
  reg write_en;
  reg [7:0] read_addr;
  reg [7:0] write_addr;
  reg [3:0] write_data;
  wire [3:0] read_data_ref, read_data_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({read_data_ref} !== {read_data_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {read_data_ref}, {read_data_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .read_en(read_en),
      .write_en(write_en),
      .read_addr(read_addr),
      .write_addr(write_addr),
      .write_data(write_data),
      .read_data(read_data_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst_n(rst_n),
      .read_en(read_en),
      .write_en(write_en),
      .read_addr(read_addr),
      .write_addr(write_addr),
      .write_data(write_data),
      .read_data(read_data_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    read_en = 0;
    write_en = 0;
    read_addr = 0;
    write_addr = 0;
    write_data = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer i;
      for (i = 0; i < 1500; i = i + 1) begin
        @(negedge clk);
        read_en <= $urandom;
        write_en <= $urandom;
        read_addr <= $urandom_range(0,7);
        write_addr <= $urandom_range(0,7);
        write_data <= $urandom;
        rst_n <= (($urandom % 600) != 0);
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
