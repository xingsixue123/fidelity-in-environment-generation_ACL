// Reference model: decimal up/down counter, zero registered from the present value of number
module RefModule (
    input        clk,
    input        rst_n,
    input        mode,
    output reg [3:0] number,
    output reg       zero
);
    reg [3:0] nxt;
    always @* begin
        if (mode) nxt = (number == 4'd9) ? 4'd0 : number + 4'd1;
        else      nxt = (number == 4'd0) ? 4'd9 : number - 4'd1;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            zero   <= (number == 4'd0);
            number <= nxt;
        end
    end
endmodule
