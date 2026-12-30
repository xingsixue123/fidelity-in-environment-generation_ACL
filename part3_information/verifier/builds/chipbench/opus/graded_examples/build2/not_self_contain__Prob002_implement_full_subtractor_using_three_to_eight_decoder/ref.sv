// Reference full subtractor: D = A - B - Ci (difference bit), Co = borrow out.
// (decoder_38 is supplied by the designer's own file, as the prompt instructs,
// so the environment must not define it; the reference uses its own helper.)
module RefModule (
    input  A,
    input  B,
    input  Ci,
    output D,
    output Co
);
    wire [7:0] yn;

    Ref_decoder_38 u_dec (.E(1'b1), .A0(Ci), .A1(B), .A2(A), .Yn(yn));

    // minterms of {A,B,Ci}: difference = 1,2,4,7 ; borrow = 1,2,3,7
    assign D  = ~(yn[1] & yn[2] & yn[4] & yn[7]);
    assign Co = ~(yn[1] & yn[2] & yn[3] & yn[7]);
endmodule

module Ref_decoder_38 (
    input            E,
    input            A0,
    input            A1,
    input            A2,
    output reg [7:0] Yn
);
    always @(*) begin
        Yn = 8'hFF;
        if (E) Yn[{A2, A1, A0}] = 1'b0;
    end
endmodule
