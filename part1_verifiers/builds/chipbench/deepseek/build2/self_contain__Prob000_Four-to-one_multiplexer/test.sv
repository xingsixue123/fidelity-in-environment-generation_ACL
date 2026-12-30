`timescale 1ns/1ps
module tb;
  reg [1:0] d0,d1,d2,d3,sel;
  wire [1:0] mux_r,mux_d;
  integer errors=0,samples=0,k;
  RefModule r(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_r));
  TopModule d(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_d));
  task automatic apply; input [1:0] a,b,c,e,s; begin
    d0=a;d1=b;d2=c;d3=e;sel=s; #1; samples=samples+1;
    if(mux_r!==mux_d) begin errors=errors+1; if(errors<8) $display("Mismatch d=%b%b%b%b sel=%b ref=%b dut=%b",a,b,c,e,s,mux_r,mux_d); end
  end endtask
  initial begin
    d0=0;d1=0;d2=0;d3=0;sel=0;
    apply(2'b11,2'b10,2'b01,2'b00,2'b00);
    apply(2'b11,2'b10,2'b01,2'b00,2'b01);
    apply(2'b11,2'b10,2'b01,2'b00,2'b10);
    apply(2'b11,2'b10,2'b01,2'b00,2'b11);
    for(k=0;k<2000;k=k+1) apply($urandom,$urandom,$urandom,$urandom,$urandom);
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
