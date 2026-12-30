module RefModule (
    input wire clk,
    input logic rst,
    input logic signed_div_i,
    input logic [31:0] opdata1_i,
    input logic [31:0] opdata2_i,
    input logic start_i,
    input logic annul_i,
    output logic [63:0] result_o,
    output logic ready_o
);
    logic running, done;
    logic [31:0] dividend, divisor, quotient, remainder;
    logic signed_mode, neg_quot, neg_rem;
    int step;

    always_ff @(posedge clk) begin
        if (rst) begin
            running <= 0;
            done <= 0;
            step <= 0;
            ready_o <= 0;
            result_o <= 64'b0;
            quotient <= 0;
            remainder <= 0;
            dividend <= 0;
            divisor <= 0;
            signed_mode <= 0;
            neg_quot <= 0;
            neg_rem <= 0;
        end else if (done) begin
            ready_o <= start_i;
            result_o <= start_i ? result_o : 64'b0;
            if (!start_i || annul_i) done <= 0;
        end else if (annul_i) begin
            running <= 0;
            done <= 0;
            ready_o <= 0;
            result_o <= 0;
            step <= 0;
        end else if (running) begin
            if (divisor == 0) begin
                running <= 0;
                done <= 1;
                ready_o <= 1;
                result_o <= 64'b0;
                step <= 0;
            end else begin
                if (step < 32) begin
                    {remainder, quotient} <= {remainder[30:0], quotient[31:0], dividend[31]};
                    if ({remainder[30:0], dividend[31]} >= divisor) begin
                        remainder <= {remainder[30:0], dividend[31]} - divisor;
                        quotient <= quotient + 1;
                    end
                    dividend <= dividend << 1;
                    step <= step + 1;
                end else begin
                    if (start_i) begin
                        running <= 0;
                        done <= 1;
                        ready_o <= 1;
                        result_o <= {
                            (signed_mode && neg_rem) ? -remainder : remainder,
                            (signed_mode && neg_quot) ? -quotient : quotient
                        };
                    end else begin
                        running <= 0;
                        ready_o <= 0;
                        result_o <= 0;
                    end
                    step <= 0;
                end
            end
        end else if (start_i) begin
            signed_mode <= signed_div_i;
            neg_quot <= signed_div_i && (opdata1_i[31] != opdata2_i[31]);
            neg_rem <= signed_div_i && opdata1_i[31];
            dividend <= (signed_div_i && opdata1_i[31]) ? -opdata1_i : opdata1_i;
            divisor <= (signed_div_i && opdata2_i[31]) ? -opdata2_i : opdata2_i;
            quotient <= 0;
            remainder <= 0;
            running <= 1;
            step <= 0;
            ready_o <= 0;
            result_o <= 0;
        end else begin
            ready_o <= 0;
            result_o <= 0;
        end
    end
endmodule

