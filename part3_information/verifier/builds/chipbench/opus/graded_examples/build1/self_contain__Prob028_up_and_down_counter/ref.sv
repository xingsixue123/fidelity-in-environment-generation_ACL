module RefModule (
    input            clk,
    input            rst_n,
    input            mode,
    output reg [3:0] number,
    output reg       zero
);
    // Decimal up/down counter (0..9) with async active-low reset (number=0, zero=0).
    // zero is registered from the PRESENT value of number (high in the cycle after number==0).
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            zero <= (number == 4'd0);
            if (mode) number <= (number >= 4'd9) ? 4'd0 : number + 4'd1;
            else      number <= (number == 4'd0) ? 4'd9 : number - 4'd1;
        end
    end
endmodule
