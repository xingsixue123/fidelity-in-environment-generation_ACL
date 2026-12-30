module RefModule(
    input  clk,
    input  rst_n,
    input  valid_in,
    input  [23:0] data_in,
    output reg valid_out,
    output reg [127:0] data_out
);
    reg [151:0] win;
    reg [4:0] cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            win <= 152'd0;
            cnt <= 5'd0;
            valid_out <= 1'b0;
            data_out <= 128'd0;
        end else begin
            valid_out <= 1'b0;
            if (valid_in) begin
                if (cnt == 5'd5) begin
                    data_out <= {win[119:0], data_in[23:16]};
                    valid_out <= 1'b1;
                    win <= {128'd0, data_in[15:0]};
                end else if (cnt == 5'd10) begin
                    data_out <= {win[111:0], data_in[23:8]};
                    valid_out <= 1'b1;
                    win <= {144'd0, data_in[7:0]};
                end else if (cnt == 5'd15) begin
                    data_out <= {win[103:0], data_in[23:0]};
                    valid_out <= 1'b1;
                    win <= 152'd0;
                end else begin
                    win <= {win[127:0], data_in};
                end
                cnt <= (cnt == 5'd15) ? 5'd0 : (cnt + 5'd1);
            end
        end
    end
endmodule
