module RefModule (
    input wire [7:0] in_A,
    input wire [7:0] in_B,
    input wire [1:0] in_operation,
    output logic [7:0] out_c
);
wire [7:0] aa,oo,ss,ll;
bit_8_AND u_and(.aANDb(aa),.A(in_A),.B(in_B));
bit_8_OR u_or(.aORb(oo),.A(in_A),.B(in_B));
bit_8_ADDER u_add(.aPlusb(ss),.A(in_A),.B(in_B),.carry_in(in_operation[0]));
mux_2X1 u_logic(.O(ll),.I0(aa),.I1(oo),.sel(in_operation[0]));
mux_2X1 u_result(.O(out_c),.I0(ll),.I1(ss),.sel(in_operation[1]));
endmodule
