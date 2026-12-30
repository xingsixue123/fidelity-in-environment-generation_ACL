`default_nettype wire
module RefModule (
    input  [7:0] in_A,
    input  [7:0] in_B,
    input  [1:0] in_operation,
    output [7:0] out_c
);
    // The provided submodules must be part of the submission; they are instantiated here
    // so that a submission without them (or with different ports) does not compile.
    wire [7:0] p_and, p_or, p_add, p_mux;
    bit_8_AND   ref_and_presence (.aANDb(p_and), .A(in_A), .B(in_B));
    bit_8_OR    ref_or_presence  (.aORb(p_or), .A(in_A), .B(in_B));
    bit_8_ADDER ref_add_presence (.aPlusb(p_add), .A(in_A), .B(in_B), .carry_in(in_operation[0]));
    mux_2X1     ref_mux_presence (.O(p_mux), .I0(p_and), .I1(p_or), .sel(in_operation[0]));

    // reference behaviour
    reg [7:0] r;
    always @(*) begin
        case (in_operation)
            2'b00: r = in_A & in_B;
            2'b01: r = in_A | in_B;
            2'b10: r = in_A + in_B;
            default: r = in_A + ~in_B;   // A - B - 1 (mod 256)
        endcase
    end
    assign out_c = r;
endmodule
