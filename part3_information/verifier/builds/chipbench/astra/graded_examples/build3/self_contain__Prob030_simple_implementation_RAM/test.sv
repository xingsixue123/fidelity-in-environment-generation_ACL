`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n;
reg read_en;
reg write_en;
reg [7:0] read_addr;
reg [7:0] write_addr;
reg [3:0] write_data;
wire [3:0] read_data_ref, read_data_dut;
RefModule reference(
    .clk(clk),
    .rst_n(rst_n),
    .read_en(read_en),
    .write_en(write_en),
    .read_addr(read_addr),
    .write_addr(write_addr),
    .write_data(write_data),
    .read_data(read_data_ref)
);
TopModule candidate(
    .clk(clk),
    .rst_n(rst_n),
    .read_en(read_en),
    .write_en(write_en),
    .read_addr(read_addr),
    .write_addr(write_addr),
    .write_data(write_data),
    .read_data(read_data_dut)
);
integer errors=0, samples=0;
reg checking=1;
reg [31:0] rng=32'hc0ffee37;
function automatic [31:0] rnd;
  begin
    rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng;
  end
endfunction
task check;
  begin
    if(checking) begin
    samples=samples+1;
    if ((read_data_dut !== read_data_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask
// Inputs change with the clock low; sample both before and after active edges.
task tick;
  begin
    #2; check(); #2; clk=1; #1; check();
    #4; clk=0; #1; check();
  end
endtask
task reset_dut;
  begin
    
    rst_n=0; #1; check();
    repeat (2) tick(); checking=1; check();
    rst_n=1; #1; check();
  end
endtask

integer i,j,k;
initial begin
  #1;
  rst_n=1; read_en=0; write_en=0; read_addr=0; write_addr=0; write_data=0;
 #1;
reset_dut();
write_en=0;read_en=1;for(i=0;i<8;i=i+1)begin read_addr=i;tick();end
for(i=0;i<16;i=i+1)begin
 write_en=1;read_en=1;for(j=0;j<8;j=j+1)begin write_addr=j;read_addr=j;write_data=i;tick();end
 write_en=0;for(j=0;j<8;j=j+1)begin read_addr=j;tick();end
end
for(i=0;i<1000;i=i+1)begin read_en=rnd();write_en=rnd();read_addr=rnd()%8;write_addr=rnd()%8;write_data=rnd();tick();end
write_en=0;reset_dut();read_en=1;for(i=0;i<8;i=i+1)begin read_addr=i;tick();end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
