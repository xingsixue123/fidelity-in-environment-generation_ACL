module RefModule(input [7:0] in_A,in_B,input [1:0] in_operation,output [7:0] out_c);
    wire [7:0] aandb,aorb,aplusb,logic_result;
    bit_8_AND u_and(.aANDb(aandb),.A(in_A),.B(in_B));
    bit_8_OR u_or(.aORb(aorb),.A(in_A),.B(in_B));
    bit_8_ADDER u_add(.aPlusb(aplusb),.A(in_A),.B(in_B),.carry_in(in_operation[0]));
    mux_2X1 u_logic(.O(logic_result),.I0(aandb),.I1(aorb),.sel(in_operation[0]));
    mux_2X1 u_output(.O(out_c),.I0(logic_result),.I1(aplusb),.sel(in_operation[1]));
endmodule
