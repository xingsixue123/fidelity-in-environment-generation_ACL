module RefModule(input[7:0]in_A,in_B,input[1:0]in_operation,output[7:0]out_c);
wire[7:0]a,o,sum,l;wire[7:0]arith;bit_8_AND u0(a,in_A,in_B);bit_8_OR u1(o,in_A,in_B);
bit_8_ADDER u2(sum,in_A,in_B,in_operation[0]);mux_2X1 u3(l,a,o,in_operation[0]);mux_2X1 u4(arith,l,sum,in_operation[1]);assign out_c=arith;
endmodule
