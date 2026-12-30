`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg rst_n;
  reg in_read_en;
  reg in_write_en;
  reg [7:0] in_read_addr;
  reg [7:0] in_write_addr;
  reg [3:0] in_write_data;
  wire [3:0] out_read_data_ref;
  wire [3:0] out_read_data_dut;
  wire tb_match = ({out_read_data_ref} === ({out_read_data_ref} ^ {out_read_data_dut} ^ {out_read_data_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.clk(clk), .rst_n(rst_n), .read_en(in_read_en), .write_en(in_write_en), .read_addr(in_read_addr), .write_addr(in_write_addr), .write_data(in_write_data), .read_data(out_read_data_ref));
  TopModule top_i (.clk(clk), .rst_n(rst_n), .read_en(in_read_en), .write_en(in_write_en), .read_addr(in_read_addr), .write_addr(in_write_addr), .write_data(in_write_data), .read_data(out_read_data_dut));
  task step(input integer unused);
    begin
      @(posedge clk);
      #1;
      clocks = clocks + 1;
      if (!tb_match) begin
        if (errors == 0) $display("First mismatch at %0t", $time);
        errors = errors + 1;
      end
    end
  endtask
  task randomize_inputs;
    begin
      in_read_en = $urandom;
      in_write_en = $urandom;
      in_read_addr = $urandom;
      in_write_addr = $urandom;
      in_write_data = $urandom;
    end
  endtask
  initial begin
    rst_n = 0;
    randomize_inputs();
    repeat (3) step(0);
    rst_n = 1;
    for (i = 0; i < 300; i = i + 1) begin
      #6 randomize_inputs();
      step(0);
    end
    #1 $finish;
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, clocks);
  end
endmodule
