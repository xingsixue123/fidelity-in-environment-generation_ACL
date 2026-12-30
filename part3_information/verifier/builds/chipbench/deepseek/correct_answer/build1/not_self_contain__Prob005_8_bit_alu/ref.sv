//AND
module Ref_bit_8_AND(aANDb,A,B);
	output reg [7:0] aANDb;
	input [7:0]A,B;
	always @(*)
		begin
			aANDb <= A&B;
		end
endmodule

//OR
module Ref_bit_8_OR(
	output reg [7:0]aORb,
	input [7:0]A,
	input [7:0]B
);
	always @(*)
		begin
			aORb <= A|B;
		end
endmodule

//8 bit adder
module Ref_bit_8_ADDER(
	output reg [7:0]aPlusb,
	input [7:0]A,
	input [7:0]B,
	input carry_in);
	reg [7:0]BB;
	always @(*)
		begin
			if(carry_in == 1)
				BB <= ~B;
			else
				BB <= B;
         aPlusb <= A + BB;
		end
endmodule

//2 X 1 multiplxer
module Ref_mux_2X1(
	output reg [7:0]O,
	input [7:0]I0,
	input [7:0]I1,
	input sel);

	always @(*)
		begin
			if(sel == 0)
				O <= I0;
			else
				O <= I1;
		end
endmodule

// 8-bit Ref_ALU top level
// in_operation[0]: selects OR/AND and add/subtract (A + ~B when 1)
// in_operation[1]: selects logic result (0) or arithmetic result (1)
module RefModule (
    input  wire [7:0] in_A,
    input  wire [7:0] in_B,
    input  wire [1:0] in_operation,
    output wire [7:0] out_c
);
    wire [7:0] and_r, or_r, add_r, logic_r;

    Ref_bit_8_AND u_and (.aANDb(and_r), .A(in_A), .B(in_B));
    Ref_bit_8_OR  u_or  (.aORb(or_r),   .A(in_A), .B(in_B));
    Ref_bit_8_ADDER u_add (.aPlusb(add_r), .A(in_A), .B(in_B), .carry_in(in_operation[0]));

    Ref_mux_2X1 u_mux_logic (.O(logic_r), .I0(and_r), .I1(or_r),  .sel(in_operation[0]));
    Ref_mux_2X1 u_mux_out   (.O(out_c),   .I0(logic_r), .I1(add_r), .sel(in_operation[1]));
endmodule
