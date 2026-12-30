module RefModule (
    input  A,
    input  B,
    input  Ci,
    output D,
    output Co
);
    // full subtractor A - B - Ci :  D = difference bit, Co = borrow out
    // (lookup table written out minterm by minterm, index = {A, B, Ci})
    wire [2:0] s = {A, B, Ci};
    reg d_r, co_r;
    assign D  = d_r;
    assign Co = co_r;
    always @* begin
        case (s)
            3'b000: begin d_r = 1'b0; co_r = 1'b0; end   // 0-0-0 =  0
            3'b001: begin d_r = 1'b1; co_r = 1'b1; end   // 0-0-1 = -1
            3'b010: begin d_r = 1'b1; co_r = 1'b1; end   // 0-1-0 = -1
            3'b011: begin d_r = 1'b0; co_r = 1'b1; end   // 0-1-1 = -2
            3'b100: begin d_r = 1'b1; co_r = 1'b0; end   // 1-0-0 =  1
            3'b101: begin d_r = 1'b0; co_r = 1'b0; end   // 1-0-1 =  0
            3'b110: begin d_r = 1'b0; co_r = 1'b0; end   // 1-1-0 =  0
            3'b111: begin d_r = 1'b1; co_r = 1'b1; end   // 1-1-1 = -1
            default: begin d_r = 1'bx; co_r = 1'bx; end
        endcase
    end
endmodule
