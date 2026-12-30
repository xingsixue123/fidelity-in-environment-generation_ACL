`timescale 1ns/1ps
module tb;
    reg A,B,Ci;
    wire rd,rc,dd,dc;
    integer errors=0,samples=0,i;
    RefModule r(.A(A),.B(B),.Ci(Ci),.D(rd),.Co(rc));
    TopModule d(.A(A),.B(B),.Ci(Ci),.D(dd),.Co(dc));
    initial begin
        for(i=0;i<8;i=i+1) begin
            {A,B,Ci}=i; #1;samples=samples+1;
            if({rd,rc}!==({rd,rc}^{dd,dc}^{rd,rc}))errors=errors+1;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
