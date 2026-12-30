module bit_8_AND(output reg [7:0] aANDb, input [7:0] A,B);
always @(*) aANDb <= A & B;
endmodule

module bit_8_ADDER(output reg [7:0] aPlusb, input [7:0] A,B,input carry_in);
reg [7:0] BB;
always @(*) begin
    BB = carry_in ? ~B : B;
    aPlusb = A + BB;
end
endmodule

module bit_8_OR(output reg [7:0] aORb, input [7:0] A,B);
always @(*) aORb <= A | B;
endmodule

module mux_2X1(output reg [7:0] O,input [7:0] I0,I1,input sel);
always @(*) O = sel ? I1 : I0;
endmodule

module RefModule(input logic [7:0] in_A,in_B, input logic [1:0] in_operation,
    output logic [7:0] out_c);
    logic [7:0] logic_result, logic_or_result, arith_result;
    bit_8_AND and_i(.aANDb(logic_result),.A(in_A),.B(in_B));
    bit_8_OR or_i(.aORb(logic_or_result),.A(in_A),.B(in_B));
    bit_8_ADDER add_i(.aPlusb(arith_result),.A(in_A),.B(in_B),.carry_in(in_operation[0]));
    always_comb begin
        if (in_operation[1]) out_c = arith_result;
        else out_c = in_operation[0] ? logic_or_result : logic_result;
    end
endmodule
