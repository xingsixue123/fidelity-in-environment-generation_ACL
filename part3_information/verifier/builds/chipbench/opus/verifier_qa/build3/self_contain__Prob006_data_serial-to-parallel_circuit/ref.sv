// Reference: serial-to-parallel (6 bits, first bit -> LSB), async active-low reset.
module RefModule (
    input            clk,
    input            rst_n,
    input            valid_a,
    input            data_a,
    output reg       ready_a,
    output reg       valid_b,
    output reg [5:0] data_b
);
    reg [5:0] shreg;
    reg [2:0] cnt;
    wire take = valid_a & ready_a;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'd0;
            shreg   <= 6'd0;
            cnt     <= 3'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (take) begin
                shreg <= {data_a, shreg[5:1]};
                if (cnt == 3'd5) begin
                    cnt     <= 3'd0;
                    valid_b <= 1'b1;
                    data_b  <= {data_a, shreg[5:1]};
                end else begin
                    cnt <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
