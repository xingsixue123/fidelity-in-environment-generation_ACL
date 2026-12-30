module RefModule(input clk, input rst_n, input valid_a, input data_a,
                 output reg ready_a, output reg valid_b, output reg [5:0] data_b);
reg [5:0] shift;
reg [2:0] count;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        ready_a <= 1'b0; valid_b <= 1'b0; data_b <= 6'd0; shift <= 6'd0; count <= 3'd0;
    end else begin
        ready_a <= 1'b1;
        if (valid_b) valid_b <= 1'b0;
        if (ready_a && valid_a) begin
            shift <= {shift[4:0], data_a};
            if (count == 3'd5) begin
                data_b <= {shift[4:0], data_a};
                valid_b <= 1'b1;
                count <= 3'd0;
            end else count <= count + 1'b1;
        end
    end
end
endmodule
