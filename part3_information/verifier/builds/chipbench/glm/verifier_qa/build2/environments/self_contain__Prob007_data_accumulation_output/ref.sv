module RefModule(input clk, input rst_n, input [7:0] data_in, input valid_a, input ready_b,
                 output ready_a, output reg valid_b, output reg [9:0] data_out);
reg [9:0] sum;
reg [1:0] count;
wire accept = valid_a && ready_a;
assign ready_a = !(valid_b && !ready_b);
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        sum <= 10'd0; count <= 2'd0; valid_b <= 1'b0; data_out <= 10'd0;
    end else begin
        if (accept) begin
            if (count == 2'd0) sum <= data_in;
            else sum <= sum + data_in;
            if (count == 2'd3) begin
                data_out <= sum + data_in;
                valid_b <= 1'b1;
                count <= 2'd0;
            end else count <= count + 1'b1;
        end
        if (valid_b && ready_b && !(accept && count == 2'd3)) valid_b <= 1'b0;
    end
end
endmodule
