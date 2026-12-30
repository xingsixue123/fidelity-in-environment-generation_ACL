module RefModule(
    input clk,
    input rst_n,
    input valid_in,
    input [23:0] data_in,
    output reg valid_out,
    output reg [127:0] data_out
);
    reg [127:0] acc;
    reg [3:0] cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            acc <= 0; cnt <= 0; valid_out <= 0; data_out <= 0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                acc <= {acc[103:0], data_in};
                if (cnt == 4'd5) begin
                    data_out <= {acc[119:0], data_in[23:16]};
                    valid_out <= 1'b1;
                end else if (cnt == 4'd10) begin
                    data_out <= {acc[111:96], acc[95:0], data_in[23:8]};
                    valid_out <= 1'b1;
                end else if (cnt == 4'd15) begin
                    data_out <= {acc[103:0], data_in};
                    valid_out <= 1'b1;
                end
                cnt <= cnt + 1'b1;
            end
        end
    end
endmodule
