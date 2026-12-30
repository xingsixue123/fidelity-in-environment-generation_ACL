module RefModule(input clk, input rst_n, input valid_in, input [23:0] data_in,
                 output reg valid_out, output reg [127:0] data_out);
reg [127:0] acc;
reg [3:0] count;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        acc <= 128'd0; count <= 4'd0; valid_out <= 1'b0; data_out <= 128'd0;
    end else begin
        valid_out <= 1'b0;
        if (valid_in) begin
            if (count == 4'd5) data_out <= {acc[119:0], data_in[23:16]};
            else if (count == 4'd10) data_out <= {acc[111:0], data_in[23:16]};
            else if (count == 4'd15) data_out <= {acc[103:0], data_in[23:0]};
            if (count == 4'd5 || count == 4'd10 || count == 4'd15) valid_out <= 1'b1;
            acc <= {acc[103:0], data_in};
            count <= count + 1'b1;
        end
    end
end
endmodule
