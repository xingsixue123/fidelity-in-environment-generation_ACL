// Reference serial-to-parallel converter (6 bits, first bit in the LSB).
// ready_a is a register: 0 during reset, 1 from the first clock edge after reset release on.
// A bit is received on an edge where valid_a && ready_a (ready_a as before the edge).
// data_b and valid_b change only at the edge that receives the sixth bit; valid_b lasts one cycle.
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
    reg [4:0] acc;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'b0;
            cnt     <= 3'd0;
            acc     <= 5'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                if (cnt == 3'd5) begin
                    data_b  <= {data_a, acc};
                    valid_b <= 1'b1;
                    cnt     <= 3'd0;
                end else begin
                    acc[cnt] <= data_a;
                    cnt      <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
