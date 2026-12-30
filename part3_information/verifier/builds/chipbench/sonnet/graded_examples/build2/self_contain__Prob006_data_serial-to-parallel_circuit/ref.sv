// Reference: 1-bit -> 6-bit serial-to-parallel converter. Async active-low reset clears everything (ready_a = 0).
// ready_a rises at the first clock edge after reset release; a bit is received when valid_a && ready_a at a clock edge.
// The 6th received bit updates data_b (first bit in LSB) and raises valid_b for exactly one cycle.
module RefModule (
    input        clk,
    input        rst_n,
    input        valid_a,
    input        data_a,
    output reg   ready_a,
    output reg   valid_b,
    output reg [5:0] data_b
);
    reg [2:0] cnt;
    reg [4:0] sh;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'd0;
            cnt     <= 3'd0;
            sh      <= 5'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (ready_a && valid_a) begin
                if (cnt == 3'd5) begin
                    data_b  <= {data_a, sh};
                    valid_b <= 1'b1;
                    cnt     <= 3'd0;
                end else begin
                    sh[cnt] <= data_a;
                    cnt     <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
