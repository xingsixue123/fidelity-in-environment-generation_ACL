module tb;
    logic A,B,Ci;wire rd,rc,dd,dc;integer errors=0,samples=0,i;
    RefModule r(.A,.B,.Ci,.D(rd),.Co(rc));TopModule d(.A,.B,.Ci,.D(dd),.Co(dc));
    initial for(i=0;i<8;i=i+1)begin {A,B,Ci}=i;#1;samples=samples+1;if({rd,rc}!=={dd,dc})errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
