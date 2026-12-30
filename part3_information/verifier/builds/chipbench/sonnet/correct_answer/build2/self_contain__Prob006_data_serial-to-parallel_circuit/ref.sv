// Reference model: serial-to-parallel converter, valid/ready input, valid-only output.
module RefModule (
    input            clk,
    input            rst_n,
    input            valid_a,
    input            data_a,
    output reg       ready_a,
    output reg       valid_b,
    output reg [5:0] data_b
);
    reg [5:0] word;
    reg [2:0] cnt;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'd0;
            word    <= 6'd0;
            cnt     <= 3'd0;
        end else begin
            ready_a <= 1'b1;          // rises at the first edge after reset release
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                if (cnt == 3'd5) begin
                    data_b  <= {data_a, word[4:0]};
                    valid_b <= 1'b1;
                    cnt     <= 3'd0;
                end else begin
                    word[cnt] <= data_a;
                    cnt       <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
