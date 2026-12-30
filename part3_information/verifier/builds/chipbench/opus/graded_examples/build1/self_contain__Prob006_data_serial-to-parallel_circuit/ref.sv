module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       valid_a,
    input  wire       data_a,
    output reg        ready_a,
    output reg        valid_b,
    output reg  [5:0] data_b
);
    reg [5:0] sr;    // received bits, newest at bit 5 (shifts right)
    reg [2:0] cnt;   // bits of the current word already received (0..5)

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'd0;
            sr      <= 6'd0;
            cnt     <= 3'd0;
        end else begin
            ready_a <= 1'b1;               // rises at the first edge after reset release
            valid_b <= 1'b0;
            if (ready_a && valid_a) begin
                sr <= {data_a, sr[5:1]};
                if (cnt == 3'd5) begin
                    cnt     <= 3'd0;
                    data_b  <= {data_a, sr[5:1]};   // first bit -> LSB, sixth bit -> MSB
                    valid_b <= 1'b1;
                end else begin
                    cnt <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
