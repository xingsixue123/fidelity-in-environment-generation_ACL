module RefModule (
    input            clk,
    input            rst_n,
    input            valid_a,
    input            data_a,
    output reg       ready_a,
    output reg       valid_b,
    output reg [5:0] data_b
);
    reg [5:0] data_r;   // received bits shift in from the MSB side (first bit ends in bit 0)
    reg [2:0] cnt;      // number of bits of the current word already received (0..5)

    wire take = ready_a && valid_a;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt     <= 3'd0;
            data_r  <= 6'b0;
            data_b  <= 6'b0;
            valid_b <= 1'b0;
            ready_a <= 1'b0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (take) begin
                data_r <= {data_a, data_r[5:1]};
                if (cnt == 3'd5) begin
                    cnt     <= 3'd0;
                    data_b  <= {data_a, data_r[5:1]};
                    valid_b <= 1'b1;
                end else begin
                    cnt <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
