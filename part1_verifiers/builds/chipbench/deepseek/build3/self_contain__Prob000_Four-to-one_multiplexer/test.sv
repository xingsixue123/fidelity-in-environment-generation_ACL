`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [1:0] d0,d1,d2,d3,sel; wire [1:0] o1,o2; integer errors=0,samples=0,i;
    RefModule r(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(o1));
    TopModule d(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(o2));
    always @(posedge clk) begin #1; samples=samples+1; if(o1!==o2) begin errors=errors+1; if(errors<5) $display("bad sel=%b d=%b%b%b%b ref=%b dut=%b",sel,d0,d1,d2,d3,o1,o2); end end
    initial begin
        d0=2'b11; d1=2'b10; d2=2'b01; d3=2'b00; sel=0;
        for(i=0;i<100;i=i+1) begin @(negedge clk); d0=$urandom; d1=$urandom; d2=$urandom; d3=$urandom; sel=i[1:0]; end
        repeat(3) @(negedge clk); $finish;
    end
    initial begin #10000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
