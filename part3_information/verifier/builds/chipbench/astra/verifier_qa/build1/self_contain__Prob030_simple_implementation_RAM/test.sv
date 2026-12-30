`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst_n=0;
  reg read_en=0;
  reg write_en=0;
  reg [7:0] read_addr=0;
  reg [7:0] write_addr=0;
  reg [3:0] write_data=0;
  wire [3:0] read_data_ref;
  wire [3:0] read_data_dut;
  integer errors=0, samples=0;
  integer i,j,k;
  reg [31:0] seed=32'h58ab1e37;
  function automatic [31:0] rng;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  // Only X bits in the reference are wildcards; Z must match exactly.
  function automatic same(input [255:0] a,b, input integer n);
    integer bitno;
    begin same=1; for(bitno=0;bitno<n;bitno=bitno+1)
      if(a[bitno] !== 1'bx && a[bitno] !== b[bitno]) same=0;
    end
  endfunction

  RefModule ref_inst(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
  TopModule dut_inst(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(read_data_ref, read_data_dut, 4)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check; end
  always @(negedge rst_n) begin #1; check; end

  task tick; begin @(negedge clk); #2; end endtask

  initial begin

    rst_n=1; #2; rst_n=0; #21; rst_n=1;

read_en=1;
for(i=0;i<8;i=i+1) begin read_addr=i; tick; end
read_en=0; write_en=1;
for(i=0;i<8;i=i+1) begin write_addr=i; write_data=i+8; tick; end
write_en=0; read_en=1;
for(i=0;i<8;i=i+1) begin read_addr=i; tick; end
repeat(1800) begin tick; read_en=rng(); write_en=rng(); read_addr=rng()%8; write_addr=(rng()%2)?read_addr:rng()%8; write_data=rng(); end
read_en=0; write_en=0;
tick; #1; rst_n=0; #6; rst_n=1;

write_en=1; for(i=0;i<8;i=i+1) begin write_addr=i; write_data=15-i; tick; end
write_en=0; read_en=1; for(i=0;i<8;i=i+1) begin read_addr=i; tick; end

    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
