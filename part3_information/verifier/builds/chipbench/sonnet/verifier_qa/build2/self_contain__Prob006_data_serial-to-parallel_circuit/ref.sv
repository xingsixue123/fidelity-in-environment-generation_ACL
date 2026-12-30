module RefModule (
    input            clk,
    input            rst_n,
    input            valid_a,
    input            data_a,
    output reg       ready_a,
    output reg       valid_b,
    output reg [5:0] data_b
);
    reg [2:0] cnt;      // number of bits of the current word already received (0..5)
    reg [4:0] part;     // first five bits of the current word, first bit ends in part[0]

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'd0;
            cnt     <= 3'd0;
            part    <= 5'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                if (cnt == 3'd5) begin
                    data_b  <= {data_a, part};
                    valid_b <= 1'b1;
                    cnt     <= 3'd0;
                end else begin
                    part <= {data_a, part[4:1]};
                    cnt  <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
