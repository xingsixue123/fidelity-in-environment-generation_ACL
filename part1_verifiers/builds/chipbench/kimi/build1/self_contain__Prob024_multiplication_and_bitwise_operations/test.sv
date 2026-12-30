module tb;
    logic [7:0] A;wire [15:0] r,d;integer errors=0,samples=0,i;RefModule x(.*,.B(r));TopModule y(.*,.B(d));
    initial for(i=0;i<256;i=i+1)begin A=i;#1;samples=samples+1;if(r!==d)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
