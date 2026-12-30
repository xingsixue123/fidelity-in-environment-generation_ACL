module RefModule(
    input  [7:0] in_A,
    input  [7:0] in_B,
    input  [1:0] in_operation,
    output [7:0] out_c
);
    wire [7:0] d_and, d_or, d_add, d_logic, d_final;
    bit_8_AND u_and (.aANDb(d_and), .A(in_A), .B(in_B));
    bit_8_OR  u_or  (.aORb(d_or),   .A(in_A), .B(in_B));
    bit_8_ADDER u_add (.aPlusb(d_add), .A(in_A), .B(in_B), .carry_in(in_operation[0]));
    mux_2X1 u_logic (.O(d_logic), .I0(d_and), .I1(d_or), .sel(in_operation[0]));
    mux_2X1 u_final (.O(d_final), .I0(d_logic), .I1(d_add), .sel(in_operation[1]));
    reg [7:0] out_c_r;
    always @(*) begin
        case (in_operation)
            2'b00: out_c_r = in_A & in_B;
            2'b01: out_c_r = in_A | in_B;
            2'b10: out_c_r = in_A + in_B;
            2'b11: out_c_r = in_A + (~in_B);
            default: out_c_r = 8'd0;
        endcase
    end
    assign out_c = out_c_r;
endmodule
