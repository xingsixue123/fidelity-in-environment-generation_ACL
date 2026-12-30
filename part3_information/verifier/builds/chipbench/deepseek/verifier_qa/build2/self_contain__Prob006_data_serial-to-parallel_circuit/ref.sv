module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       valid_a,
    input  wire       data_a,
    output reg        ready_a,
    output reg        valid_b,
    output reg  [5:0] data_b
);
    reg [5:0] sr;
    reg [2:0] cnt;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b <= 6'd0;
            sr <= 6'd0;
            cnt <= 3'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                if (cnt == 3'd5) begin
                    data_b <= {data_a, sr[4:0]};
                    valid_b <= 1'b1;
                    cnt <= 3'd0;
                    sr <= 6'd0;
                end else begin
                    sr[cnt] <= data_a;
                    cnt <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
