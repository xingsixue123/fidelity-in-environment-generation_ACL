module RefModule(
    input clk,
    input rst_n,
    input mode,
    output reg [3:0] number,
    output reg zero
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin number <= 0; zero <= 0; end
        else begin
            if (mode) number <= (number == 4'd9) ? 4'd0 : number + 1'b1;
            else number <= (number == 4'd0) ? 4'd9 : number - 1'b1;
            zero <= (number == 4'd0);
        end
    end
endmodule
