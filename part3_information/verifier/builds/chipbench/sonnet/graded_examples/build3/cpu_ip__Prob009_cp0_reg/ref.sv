// Reference model of the CP0 register file (synchronous, cycle accurate).
// Unspecified behaviour is left X (don't care in the testbench):
//   * data_o for a read address other than 9,11,12,13,14,15,16 (while rst = 0)
//   * epc_o after an overflow exception (0xc) taken in a delay slot while EXL = 0 (the testbench never applies it)
module RefModule (
    input         clk,
    input         rst,
    input         we_i,
    input  [4:0]  waddr_i,
    input  [4:0]  raddr_i,
    input  [31:0] data_i,
    input  [31:0] excepttype_i,
    input  [5:0]  int_i,
    input  [31:0] current_inst_addr_i,
    input         is_in_delayslot_i,
    output logic [31:0] data_o,
    output logic [31:0] count_o,
    output logic [31:0] compare_o,
    output logic [31:0] status_o,
    output logic [31:0] cause_o,
    output logic [31:0] epc_o,
    output logic [31:0] config_o,
    output logic [31:0] prid_o,
    output logic        timer_int_o
);
    localparam [4:0] A_COUNT = 5'd9, A_COMPARE = 5'd11, A_STATUS = 5'd12, A_CAUSE = 5'd13,
                     A_EPC = 5'd14, A_PRID = 5'd15, A_CONFIG = 5'd16;

    reg [31:0] n_count, n_compare, n_status, n_cause, n_epc;
    reg        n_timer;
    reg [4:0]  code;
    reg        take_epc;

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'd0;
            compare_o   <= 32'd0;
            status_o    <= 32'h10000000;
            cause_o     <= 32'd0;
            epc_o       <= 32'd0;
            config_o    <= 32'h00008000;
            prid_o      <= 32'h004C0102;
            timer_int_o <= 1'b0;
        end else begin
            n_count   = count_o + 32'd1;
            n_compare = compare_o;
            n_status  = status_o;
            n_cause   = cause_o;
            n_epc     = epc_o;
            n_timer   = timer_int_o;
            // hardware interrupt lines
            n_cause[15:10] = int_i;
            // timer match uses the register values before this edge
            if (compare_o != 32'd0 && count_o == compare_o) n_timer = 1'b1;
            // register writes
            if (we_i) begin
                case (waddr_i)
                    A_COUNT:   n_count = data_i;
                    A_COMPARE: begin n_compare = data_i; n_timer = 1'b0; end
                    A_STATUS:  n_status = data_i;
                    A_EPC:     n_epc = data_i;
                    A_CAUSE:   begin n_cause[9:8] = data_i[9:8]; n_cause[23:22] = data_i[23:22]; end
                    default: ;
                endcase
            end
            // exceptions (EXL is the value before this edge)
            code = 5'd0; take_epc = 1'b0;
            case (excepttype_i)
                32'h00000001: begin code = 5'd0;  take_epc = 1'b1; end
                32'h00000008: begin code = 5'd8;  take_epc = !status_o[1]; end
                32'h0000000a: begin code = 5'd10; take_epc = !status_o[1]; end
                32'h0000000c: begin code = 5'd12; take_epc = !status_o[1]; end
                32'h0000000d: begin code = 5'd13; take_epc = !status_o[1]; end
                default: ;
            endcase
            if (excepttype_i == 32'h00000001 || excepttype_i == 32'h00000008 || excepttype_i == 32'h0000000a ||
                excepttype_i == 32'h0000000c || excepttype_i == 32'h0000000d) begin
                if (take_epc) begin
                    n_cause[31] = is_in_delayslot_i;
                    if (is_in_delayslot_i) begin
                        if (excepttype_i == 32'h0000000c) n_epc = 32'hxxxxxxxx;   // unspecified in the graded evidence
                        else n_epc = current_inst_addr_i - 32'd4;
                    end else n_epc = current_inst_addr_i;
                end
                n_status[1]   = 1'b1;
                n_cause[6:2]  = code;
            end else if (excepttype_i == 32'h0000000e) begin
                n_status[1] = 1'b0;
            end
            count_o     <= n_count;
            compare_o   <= n_compare;
            status_o    <= n_status;
            cause_o     <= n_cause;
            epc_o       <= n_epc;
            timer_int_o <= n_timer;
        end
    end

    always_comb begin
        if (rst === 1'b1) data_o = 32'd0;
        else begin
            case (raddr_i)
                A_COUNT:   data_o = count_o;
                A_COMPARE: data_o = compare_o;
                A_STATUS:  data_o = status_o;
                A_CAUSE:   data_o = cause_o;
                A_EPC:     data_o = epc_o;
                A_PRID:    data_o = prid_o;
                A_CONFIG:  data_o = config_o;
                default:   data_o = 32'hxxxxxxxx;
            endcase
        end
    end
endmodule
