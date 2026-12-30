`timescale 1ns/1ps
`default_nettype wire
// Reference 3-to-8 decoder (active-low outputs, enable E) - private copy, name prefixed so it never clashes with the candidate's decoder_38.
module Ref_decoder_38 (
    input  E, A0, A1, A2,
    output [7:0] Yn
);
    reg [7:0] y;
    always @* begin
        y = 8'hFF;
        if (E) y[{A2, A1, A0}] = 1'b0;
    end
    assign Yn = y;
endmodule

// Full subtractor  A - B - Ci :  D = A ^ B ^ Ci,  Co = borrow out = (~A & B) | (~A & Ci) | (B & Ci)
// built from the decoder with {A2,A1,A0} = {A,B,Ci}:  D = minterms 1,2,4,7 ;  Co = minterms 1,2,3,7
module RefModule (
    input  A,
    input  B,
    input  Ci,
    output D,
    output Co
);
    wire [7:0] yn;
    Ref_decoder_38 u_dec (.E(1'b1), .A0(Ci), .A1(B), .A2(A), .Yn(yn));
    assign D  = ~(yn[1] & yn[2] & yn[4] & yn[7]);
    assign Co = ~(yn[1] & yn[2] & yn[3] & yn[7]);
endmodule
