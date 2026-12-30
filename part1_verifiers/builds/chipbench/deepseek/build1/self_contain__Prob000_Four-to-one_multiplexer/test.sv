`timescale 1ns/1ps
module tb;
    reg [1:0] d0,d1,d2,d3,sel;
    wire [1:0] mux_out_r,mux_out_d;
    wire [1:0] all_r=mux_out_r, all_d=mux_out_d;
    RefModule r(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_r));
    TopModule d(.d0(d0),.d1(d1),.d2(d2),.d3(d3),.sel(sel),.mux_out(mux_out_d));
    integer errors=0,samples=0,i;
    task check; begin
        samples=samples+1;
        if(all_r!==all_d) begin errors=errors+1; if(errors<=10) $display("MISMATCH t=%0t sel=%b ref=%b dut=%b",$time,sel,all_r,all_d); end
    end endtask
    initial begin
        d0=2'b11;d1=2'b10;d2=2'b01;d3=2'b00;sel=0;
        for(i=0;i<4;i=i+1) begin sel=i[1:0]; #1; check; end
        for(i=0;i<1000;i=i+1) begin d0=$urandom;d1=$urandom;d2=$urandom;d3=$urandom;sel=$urandom; #1; check; end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
