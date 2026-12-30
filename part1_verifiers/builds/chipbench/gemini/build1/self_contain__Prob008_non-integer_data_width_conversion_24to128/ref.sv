module RefModule (
    input  logic         clk,
    input  logic         rst_n,
    input  logic         valid_in,
    input  logic [23:0]  data_in,
    output reg           valid_out,
    output reg   [127:0] data_out
);
    logic [3:0]   cnt;
    logic [119:0] data_lock;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt       <= 4'd0;
            data_lock <= 120'd0;
            valid_out <= 1'b0;
            data_out  <= 128'd0;
        end else if (valid_in) begin
            data_lock <= {data_lock[95:0], data_in};
            cnt       <= cnt + 4'd1;
            if (cnt == 4'd5) begin
                data_out  <= {data_lock[119:0], data_in[23:16]};
                valid_out <= 1'b1;
            end else if (cnt == 4'd10) begin
                data_out  <= {data_lock[111:0], data_in[23:8]};
                valid_out <= 1'b1;
            end else if (cnt == 4'd15) begin
                data_out  <= {data_lock[103:0], data_in[23:0]};
                valid_out <= 1'b1;
            end else begin
                valid_out <= 1'b0;
            end
        end else begin
            valid_out <= 1'b0;
        end
    end
endmodule
