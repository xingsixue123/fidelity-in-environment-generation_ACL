module tb;
    logic [7:0] in_A,in_B;logic [1:0] in_operation;wire [7:0] r,d;integer errors=0,samples=0,i;
    RefModule x(.*,.out_c(r));TopModule y(.*,.out_c(d));
    initial for(i=0;i<4000;i=i+1)begin in_A=$urandom;in_B=$urandom;in_operation=i;#1;samples=samples+1;if(r!==d)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
