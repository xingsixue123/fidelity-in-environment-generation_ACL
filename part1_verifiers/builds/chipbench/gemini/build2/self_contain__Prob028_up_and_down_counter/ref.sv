module RefModule (
    input            clk,
    input            rst_n,
    input            mode,
    output reg [3:0] number,
    output reg       zero
);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            number <= 4'd0;
        end else if (mode == 1'b1) begin
            if (number == 4'd9)
                number <= 4'd0;
            else
                number <= number + 4'd1;
        end else begin
            if (number == 4'd0)
                number <= 4'd9;
            else
                number <= number - 4'd1;
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            zero <= 1'b0;
        else
            zero <= (number == 4'd0);
    end

endmodule
