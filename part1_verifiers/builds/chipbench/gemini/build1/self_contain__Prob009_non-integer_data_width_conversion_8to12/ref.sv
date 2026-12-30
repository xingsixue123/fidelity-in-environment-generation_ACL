module RefModule (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        valid_in,
    input  logic [7:0]  data_in,
    output logic        valid_out,
    output logic [11:0] data_out
);
    logic [1:0] cnt;
    logic [7:0] data_lock;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt       <= 2'd0;
            data_lock <= 8'd0;
            valid_out <= 1'b0;
            data_out  <= 12'd0;
        end else if (valid_in) begin
            data_lock <= data_in;
            if (cnt == 2'd0) begin
                cnt       <= 2'd1;
                valid_out <= 1'b0;
            end else if (cnt == 2'd1) begin
                cnt       <= 2'd2;
                data_out  <= {data_lock, data_in[7:4]};
                valid_out <= 1'b1;
            end else begin
                cnt       <= 2'd0;
                data_out  <= {data_lock[3:0], data_in};
                valid_out <= 1'b1;
            end
        end else begin
            valid_out <= 1'b0;
        end
    end
endmodule
