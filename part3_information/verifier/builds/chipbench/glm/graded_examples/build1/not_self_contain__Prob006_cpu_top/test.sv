`timescale 1ns/1ns
module tb;
  reg clk = 0;
  reg reset_n;
  reg inputReady;
  wire readM_ref, readM_dut;
  wire [15:0] address_ref, address_dut, num_inst_ref, num_inst_dut, output_port_ref, output_port_dut;
  wire [15:0] bus_ref, bus_dut;
  reg [15:0] mem [0:255];
  integer clocks = 0;
  integer errors = 0;
  integer i;
  wire tb_match = (readM_ref === readM_dut) &&
                  (address_ref === address_dut) &&
                  (num_inst_ref === num_inst_dut) &&
                  (output_port_ref === output_port_dut);
  always #5 clk = ~clk;
  assign bus_ref = readM_ref ? mem[address_ref[7:0]] : 16'bz;
  assign bus_dut = readM_dut ? mem[address_dut[7:0]] : 16'bz;
  RefModule ref_i (.readM(readM_ref), .address(address_ref), .data(bus_ref),
                   .inputReady(inputReady), .reset_n(reset_n), .clk(clk),
                   .num_inst(num_inst_ref), .output_port(output_port_ref));
  TopModule top_i (.readM(readM_dut), .address(address_dut), .data(bus_dut),
                   .inputReady(inputReady), .reset_n(reset_n), .clk(clk),
                   .num_inst(num_inst_dut), .output_port(output_port_dut));
  task step(input integer unused);
    begin
      @(posedge clk);
      #1;
      clocks = clocks + 1;
      if (!tb_match) errors = errors + 1;
    end
  endtask
  initial begin
    for (i = 0; i < 256; i = i + 1) mem[i] = 16'hf41d;
    mem[0] = 16'hf000;
    mem[1] = 16'h4107;
    mem[2] = 16'hf41c;
    mem[3] = 16'hf41d;
    reset_n = 0;
    inputReady = 0;
    repeat (3) step(0);
    reset_n = 1;
    inputReady = 1;
    repeat (80) step(0);
    #1 $finish;
  end
  initial begin
    #10000;
    $display("TIMEOUT");
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, clocks);
  end
endmodule
